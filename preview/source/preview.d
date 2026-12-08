module preview;

import imagery.io : openTiffRegion, materializeUbyte;
import imagery.analysis.rgb_histogram : RgbHistogram256, tryRgbHistogram256;
import imagery.analysis.feature_evidence : SpectralBand, BandRole, BandDomain,
    SpectralFeature, SpectralValue, SpectralProvenance, spectralRegions;
import imagery.analysis.feature_regions : Source, Sample, ImageEncoding,
    ImageBandRole, ImageGridMetadata;
import imagery.presentation.brightness_contrast : BrightnessContrast,
    tryBrightnessContrastOwned, valid;
import imagery.presentation.levels : Levels, tryLevelsOwned;
import imagery.pyramid.overview_selection : OverviewLevel, trySelectOverviewLevel;
import imageio.tiff : planRegion;
import raster : RasterLease, Region2D;
import transport.source : ByteSource, FileSource, ByteRange, SourceInfo,
    ReadLimits, ReadResult, ReadFailure, ReadError;
import std.conv : to;
import std.exception : enforce;
import std.file : getSize, readText, write, rename, mkdirRecurse;
import std.json : JSONValue, JSONType, parseJSON;
import std.math : isFinite, fabs;
import std.path : absolutePath, dirName, buildPath;

@safe:

// App policy, deliberately small. The decoder's metadata parser is contained
// additionally by the executable's address-space/CPU limits, not by a safety cast.
enum maxFileBytes = 2 * 1024 * 1024;
enum maxSourcePixels = 262_144;
enum maxRoiPixels = 16_384;
enum maxResultBytes = maxRoiPixels * 3 * float.sizeof;

private size_t natural(JSONValue v, size_t maximum)
{
    enforce(v.type == JSONType.integer && v.integer >= 0 && v.integer <= maximum,
        "Expected bounded nonnegative integer");
    return cast(size_t)v.integer;
}

private double number(JSONValue v)
{
    const n = v.type == JSONType.integer ? cast(double)v.integer : v.floating;
    enforce(isFinite(n), "Expected finite number");
    return n;
}

private double[6] affine(JSONValue v)
{
    enforce(v.arrayNoRef.length == 6, "Six affine coefficients required");
    double[6] a;
    foreach (i; 0 .. 6) a[i] = number(v[i]);
    // The slice admits only north-up PixelIsArea grids with metre spacing.
    enforce(a[2] == 0 && a[4] == 0 && a[1] > 0 && a[5] < 0 &&
        fabs(a[0]) <= 1e9 && fabs(a[3]) <= 1e9 && a[1] <= 1e6 && -a[5] <= 1e6,
        "Unsupported grid transform");
    return a;
}

private Region2D rectangle(JSONValue v, size_t w, size_t h)
{
    enforce(v.arrayNoRef.length == 4, "Four ROI coordinates required");
    const x = natural(v[0], w), y = natural(v[1], h);
    const rw = natural(v[2], w), rh = natural(v[3], h);
    enforce(rw && rh && rw <= w-x && rh <= h-y && rw <= maxRoiPixels/rh,
        "ROI outside grid or exceeds preview budget");
    return Region2D(x,y,rw,rh);
}

private struct InputLevel
{
    OverviewLevel shape;
    string rgb, nir, mask, grid, revision;
    ImageGridMetadata spatial;
}

private struct Request
{
    string identity, revision, output, cancelAt;
    InputLevel[] levels;
    Region2D roi;
    size_t targetWidth, targetHeight;
    BrightnessContrast adjustment;
    double gamma;
    JSONValue manifest;
}

private Request loadRequest(string path)
{
    enforce(getSize(path) <= 64 * 1024, "Manifest exceeds 64 KiB");
    auto j = parseJSON(readText(path));
    enforce(j["schema"].str == "dunia-preview-1", "Unknown manifest schema");
    enforce(j["roles"].arrayNoRef == [JSONValue("red"),JSONValue("green"),JSONValue("blue"),JSONValue("nearInfrared")],
        "Explicit ordered RGB/NIR roles required");
    enforce(j["rgb_unit"].str == "unit-reflectance" && j["nir_unit"].str == j["rgb_unit"].str &&
        j["sample_encoding"].str == "u8-divided-by-255" && j["presentation"].str == "numeric-channels",
        "Matching explicit reflectance units and numeric presentation required");
    enforce(j["alpha"].str == "absent" && j["nodata"].str == "external-binary-mask" &&
        j["pixel_interpretation"].str == "PixelIsArea" && j["spatial_unit"].str == "m",
        "Explicit absent alpha, external validity, PixelIsArea metre grid required");
    Request q;
    q.manifest = j;
    q.identity = j["source"].str; q.revision = j["revision"].str;
    enforce(q.identity.length && q.revision.length && j["crs"].str.length, "Missing provenance");
    const root = dirName(absolutePath(path));
    q.output = absolutePath(j["output_directory"].str, root);
    if ("cancel_at" in j.objectNoRef) q.cancelAt = j["cancel_at"].str;
    enforce(q.cancelAt == "" || q.cancelAt == "fine-before-read" ||
        q.cancelAt == "fine-after-read" || q.cancelAt == "fine-after-statistics" ||
        q.cancelAt == "fine-after-presentation" || q.cancelAt == "fine-before-publish",
        "Unknown serial cancellation checkpoint");
    const entries = j["levels"].arrayNoRef;
    enforce(entries.length && entries.length <= 8, "One to eight declared levels required");
    foreach (index, item; entries)
    {
        InputLevel level;
        const w = natural(item["width"], 4096), h = natural(item["height"], 4096);
        enforce(w && h && w <= maxSourcePixels/h, "Source level exceeds budget");
        level.shape = OverviewLevel(w,h);
        level.rgb = absolutePath(item["rgb"].str, root);
        level.nir = absolutePath(item["nir"].str, root);
        level.mask = absolutePath(item["mask"].str, root);
        level.grid = item["grid"].str;
        level.revision = item["revision"].str;
        enforce(level.grid.length && level.revision.length &&
            item["nir_grid"].str == level.grid && item["mask_grid"].str == level.grid &&
            item["nir_revision"].str == level.revision && item["mask_revision"].str == level.revision,
            "RGB/NIR/mask must declare the same grid and level revision");
        level.spatial = ImageGridMetadata(j["crs"].str, true, affine(item["affine"]));
        level.spatial.pixelSizeX = level.spatial.affine[1];
        level.spatial.pixelSizeY = -level.spatial.affine[5];
        level.spatial.pixelUnit = "m";
        if (index)
        {
            const base = q.levels[0];
            const a = level.spatial.affine, b = base.spatial.affine;
            enforce(a[0] == b[0] && a[3] == b[3] &&
                a[1]*w == b[1]*base.shape.width && a[5]*h == b[5]*base.shape.height,
                "Overview levels must cover exactly the same declared extent");
        }
        q.levels ~= level;
    }
    const base = q.levels[0].shape;
    q.roi = rectangle(j["roi"], base.width, base.height);
    q.targetWidth = natural(j["coarse_target"][0], 4096);
    q.targetHeight = natural(j["coarse_target"][1], 4096);
    q.adjustment = BrightnessContrast(number(j["brightness"]),number(j["contrast"]));
    q.gamma = number(j["gamma"]);
    enforce(valid(q.adjustment) && q.gamma > 0 && q.gamma <= 16, "Invalid presentation settings");
    return q;
}

// A finite operation budget also terminates cyclic IFD traversals in providers.
private class BudgetSource : ByteSource
{
    private ByteSource source;
    private size_t calls = 0, bytes = 0;
    this(string path) { source = new FileSource(path); }
    @property SourceInfo sourceInfo() const { return source.sourceInfo; }
    ReadResult read(ByteRange range, scope ubyte[] dst, ReadLimits limits = ReadLimits.init)
    {
        if (++calls > 8192 || range.length > 32*1024*1024-bytes)
            return ReadResult.failure(ReadFailure(ReadError.limitExceeded,0));
        bytes += range.length;
        return source.read(range,dst,limits);
    }
    ReadResult readSome(ulong offset, scope ubyte[] dst, ReadLimits limits = ReadLimits.init)
    {
        if (++calls > 8192 || dst.length > 32*1024*1024-bytes)
            return ReadResult.failure(ReadFailure(ReadError.limitExceeded,0));
        bytes += dst.length;
        return source.readSome(offset,dst,limits);
    }
}

private RasterLease!ubyte readOwned(string path, InputLevel level, Region2D roi, size_t bands)
{
    enforce(getSize(path) <= maxFileBytes, "TIFF exceeds 2 MiB input budget");
    auto source = new BudgetSource(path);
    const plan = planRegion(source,roi.x,roi.y,roi.width,roi.height);
    enforce(plan.ok, "TIFF planning failed");
    const info = plan.plan.info;
    static if (__traits(hasMember, typeof(info), "hasSubIfds"))
        enforce(!info.hasSubIfds,
            "Embedded SubIFDs require a separately qualified adapter");
    enforce(info.width == level.shape.width && info.height == level.shape.height &&
        info.samplesPerPixel == bands &&
        (info.bitsPerSample == 8 || (bands == 3 && info.bitsPerSample == 0)) && info.compression == 1 &&
        info.planarConfiguration == 1 && !info.tileCount && info.rowsPerStrip &&
        info.nextIfdOffset == 0 &&
        info.rowsPerStrip <= info.height && info.photometric == (bands == 3 ? 2 : 1),
        "Only declared u8 chunky uncompressed RGB/gray strip TIFF levels supported");
    // Embedded georeferencing/NoData is outside this manifest-only profile.
    // Never silently override contradictory producer facts.
    enforce(!info.noDataCount && !info.geoKeyDirectoryCount && !info.modelPixelScaleCount &&
        !info.modelTiepointCount && !info.modelTransformationCount,
        "Embedded spatial/NoData metadata requires a separately qualified adapter");
    enforce(plan.plan.encodedBytes <= maxFileBytes && plan.plan.decodedBytes <= maxRoiPixels*bands,
        "TIFF plan exceeds preview budget");
    // Older released inspection can leave a component-depth array unresolved.
    // Successful decoding and materializeUbyte must still establish native u8;
    // the qualified provider rejects signed or malformed SampleFormat tags.
    auto decoded = openTiffRegion(source,roi.x,roi.y,roi.width,roi.height);
    enforce(decoded.ok, "TIFF decode failed: " ~ decoded.error.to!string);
    // Older published providers lack this admission fact. Preserve their
    // decoder failure control, but never publish a successful unknown profile.
    static if (!__traits(hasMember, typeof(info), "hasSubIfds"))
        enforce(false, "Decoder cannot establish absent SubIFDs");
    auto owned = materializeUbyte(decoded.image.region,maxRoiPixels*bands);
    enforce(owned.hasValue, "Native materialization failed");
    RasterLease!ubyte result = owned.value();
    // Prove the application handoff is independent before exposing the owner.
    decoded.image.region.data[] = 0xA5;
    return result;
}

/// Application publication. Owners retain independent native and presented
/// storage; struct copies retain these owners. Spectral output is copied from
/// the synchronous public library callback before it returns.
struct PreviewFrame
{
    RasterLease!ubyte nativeRgb, nativeNir, validity;
    RasterLease!float presented;
    RgbHistogram256 statistics;
    SpectralValue[] spectral;
    JSONValue handoff;
    string stage;
}

private class ScalarProvider
{
    // The delegate retains this provider object. Owners live in fields rather
    // than destructible function locals captured by an escaping closure.
    RasterLease!ubyte pixels, mask;
    this(ref PreviewFrame frame, bool nir)
    {
        if (nir) pixels = frame.nativeNir;
        else pixels = frame.nativeRgb;
        mask = frame.validity;
    }
    void read(Region2D r, scope Sample[] output)
    {
        scope auto view = pixels.view(), validMask = mask.view();
        enforce(r.width && r.height && r.x <= view.width && r.y <= view.height &&
            r.width <= view.width-r.x && r.height <= view.height-r.y &&
            output.length == r.width*r.height, "Invalid scalar adapter region");
        foreach (y; 0 .. r.height) foreach (x; 0 .. r.width)
        {
            ubyte raw, active;
            enforce(view.trySample(0,r.x+x,r.y+y,raw) && validMask.trySample(0,r.x+x,r.y+y,active),
                "Scalar adapter sample failed");
            output[y*r.width+x] = Sample(cast(double)raw/255,[0,0,0],active != 0);
        }
    }
}

private Source bandSource(ref PreviewFrame frame, InputLevel level, string identity,
    string revision, bool nir, size_t levelIndex)
{
    auto provider = new ScalarProvider(frame,nir);
    Source source;
    source.identity = identity; source.revision = revision;
    source.grid = level.grid; source.level = levelIndex;
    source.band = nir ? "nir" : "red"; source.unit = "unit-reflectance";
    source.width = provider.pixels.view().width; source.height = provider.pixels.view().height;
    source.metadata.encoding = ImageEncoding.scalar;
    source.metadata.role = nir ? ImageBandRole.nearInfrared : ImageBandRole.red;
    source.metadata.spatial = level.spatial;
    source.read = &provider.read;
    return source;
}

private Region2D levelRoi(Request q, size_t index)
{
    const base = q.levels[0].shape, level = q.levels[index].shape;
    // Dimensions are <=4096: these outward-rounded products cannot overflow.
    const x = q.roi.x*level.width/base.width, y = q.roi.y*level.height/base.height;
    const right = ((q.roi.x+q.roi.width)*level.width+base.width-1)/base.width;
    const bottom = ((q.roi.y+q.roi.height)*level.height+base.height-1)/base.height;
    return Region2D(x,y,right-x,bottom-y);
}

private JSONValue handoff(Request q, InputLevel level, Region2D roi, size_t index)
{
    JSONValue j;
    j["source"] = q.manifest["source"]; j["revision"] = q.manifest["revision"];
    j["grid"] = JSONValue(level.grid); j["level_revision"] = JSONValue(level.revision);
    j["level"] = JSONValue(index); j["crs"] = q.manifest["crs"];
    j["roi"] = JSONValue([roi.x,roi.y,roi.width,roi.height]);
    auto a = level.spatial.affine;
    a[0] += roi.x*a[1]; a[3] += roi.y*a[5];
    j["affine"] = JSONValue(a[]);
    j["extent"] = JSONValue([a[0],a[3]+roi.height*a[5],a[0]+roi.width*a[1],a[3]]);
    j["first_pixel_center"] = JSONValue([a[0]+a[1]/2,a[3]+a[5]/2]);
    j["gsd"] = JSONValue([a[1],-a[5]]);
    foreach (key; ["roles","rgb_unit","nir_unit","sample_encoding","presentation","alpha",
        "nodata","pixel_interpretation","spatial_unit","brightness","contrast","gamma"])
        j[key] = q.manifest[key];
    j["validity_provenance"] = JSONValue(level.mask);
    j["rgb_provenance"] = JSONValue(level.rgb); j["nir_provenance"] = JSONValue(level.nir);
    j["metadata_authority"] = JSONValue("caller manifest; no CRS transformation or colour management");
    return j;
}

/// Serial application state: only a complete candidate replaces current.
/// Cancellation at a fine checkpoint leaves coarse and any copied old owners.
class PreviewSession
{
    PreviewFrame current, coarse;
    string[] progress;
    bool cancelled;
    void delegate(string) @safe onProgress;

    private bool checkpoint(Request q, string point)
    {
        progress ~= point;
        if (onProgress !is null) onProgress(point);
        if (q.cancelAt != point) return true;
        cancelled = true;
        return false;
    }

    private bool buildStage(Request q, string stage, size_t index)
    {
        PreviewFrame candidate;
        candidate.stage = stage;
        const roi = levelRoi(q,index);
        auto level = q.levels[index];
        if (!checkpoint(q,stage~"-before-read")) return false;
        candidate.nativeRgb = readOwned(level.rgb,level,roi,3);
        candidate.nativeNir = readOwned(level.nir,level,roi,1);
        candidate.validity = readOwned(level.mask,level,roi,1);
        const local = Region2D(0,0,roi.width,roi.height);
        foreach (y; 0 .. roi.height) foreach (x; 0 .. roi.width)
        {
            ubyte m;
            enforce(candidate.validity.view().trySample(0,x,y,m) && (m == 0 || m == 255),
                "Validity must be binary 0/255; edit coverage is not alpha");
        }
        if (!checkpoint(q,stage~"-after-read")) return false;
        auto stats = tryRgbHistogram256(candidate.nativeRgb.view(),local,candidate.validity.view());
        enforce(stats.hasValue, "Masked statistics failed");
        candidate.statistics = stats.value();
        candidate.handoff = handoff(q,level,roi,index);
        // The scalar sources describe the local owned ROI grid, not the parent.
        // Input origin bounds apply to the manifest. Translating that validated
        // grid into an ROI can legitimately cross the input-origin bound.
        level.spatial.affine[0] += roi.x*level.spatial.affine[1];
        level.spatial.affine[3] += roi.y*level.spatial.affine[5];
        auto red = bandSource(candidate,level,q.identity,q.revision~":"~level.revision,false,index);
        auto nir = bandSource(candidate,level,q.identity,q.revision~":"~level.revision,true,index);
        candidate.spectral = new SpectralValue[roi.width*roi.height];
        spectralRegions(SpectralBand(nir,BandRole.nearInfrared,BandDomain.unitReflectance),
            SpectralBand(red,BandRole.red,BandDomain.unitReflectance),local,
            SpectralFeature.vegetationResponse,32,
            (Region2D r, scope const(SpectralValue)[] values, SpectralProvenance origin) {
                enforce(origin.outputUnit == "1" && origin.grid == level.grid,
                    "Spectral provenance mismatch: "~origin.outputUnit~" grid="~origin.grid~" expected="~level.grid);
                foreach (y; 0 .. r.height)
                    candidate.spectral[(r.y+y)*roi.width+r.x .. (r.y+y)*roi.width+r.x+r.width] =
                        values[y*r.width .. (y+1)*r.width];
            });
        if (!checkpoint(q,stage~"-after-statistics")) return false;
        bool[3] selected = [true,true,true];
        auto adjusted = tryBrightnessContrastOwned(candidate.nativeRgb.view(),local,selected[],
            q.adjustment,candidate.validity.view(),maxResultBytes);
        enforce(adjusted.hasValue, "Brightness/contrast failed");
        RasterLease!float intermediate = adjusted.value();
        auto gamma = tryLevelsOwned(intermediate.view(),local,selected[],Levels(0,1,q.gamma,0,1),
            candidate.validity.view(),maxResultBytes);
        enforce(gamma.hasValue, "Gamma failed");
        candidate.presented = gamma.value();
        if (!checkpoint(q,stage~"-after-presentation") || !checkpoint(q,stage~"-before-publish")) return false;
        current = candidate;
        if (stage == "coarse") coarse = candidate;
        progress ~= stage~"-published";
        if (onProgress !is null) onProgress(stage~"-published");
        return true;
    }

    private void run(Request q)
    {
        OverviewLevel[] shapes;
        foreach (level; q.levels) shapes ~= level.shape;
        const selection = trySelectOverviewLevel(shapes,q.targetWidth,q.targetHeight);
        enforce(selection.hasValue && selection.value().avoidsUndersampling, "Invalid/undersampled overview request");
        if (!buildStage(q,"coarse",selection.value().index)) return;
        auto retained = coarse;
        const beforeFine = exportFrame(retained).toString();
        buildStage(q,"fine",0);
        enforce(exportFrame(retained).toString() == beforeFine, "Fine work changed old coarse owner");
    }
}

/// Materialize a portable JSON export from retained owners. Each channel is a
/// row-major float32 value promoted exactly to JSON double; invalid pixels keep
/// numeric samples but MUST be masked. Spectral undefined values export null.
JSONValue exportFrame(ref PreviewFrame frame)
{
    auto j = parseJSON(frame.handoff.toString());
    j["stage"] = JSONValue(frame.stage);
    j["export_encoding"] = JSONValue("row-major float32 values in JSON; RGB plane order; validity separate");
    const view = frame.presented.view();
    j["width"] = JSONValue(view.width); j["height"] = JSONValue(view.height);
    JSONValue[] planes;
    foreach (c; 0 .. 3)
    {
        double[] values;
        foreach (y; 0 .. view.height) foreach (x; 0 .. view.width)
        { float value; enforce(view.trySample(c,x,y,value)); values ~= cast(double)value; }
        planes ~= JSONValue(values);
    }
    j["planes"] = JSONValue(planes);
    ubyte[] mask;
    foreach (y; 0 .. view.height) foreach (x; 0 .. view.width)
    { ubyte value; enforce(frame.validity.view().trySample(0,x,y,value)); mask ~= value; }
    j["validity"] = JSONValue(mask);
    JSONValue[] spectral;
    foreach (value; frame.spectral) spectral ~= value.valid ? JSONValue(value.value) : JSONValue(null);
    j["vegetation_response"] = JSONValue(spectral);
    j["spectral_formula"] = JSONValue("(NIR-red)/(NIR+red); zero denominator invalid; unit-reflectance inputs");
    JSONValue statistics;
    statistics["included"] = JSONValue(frame.statistics.includedPixels);
    statistics["excluded"] = JSONValue(frame.statistics.excludedPixels);
    statistics["mean"] = JSONValue(frame.statistics.mean[]);
    statistics["minimum"] = JSONValue(frame.statistics.minimum[]);
    statistics["maximum"] = JSONValue(frame.statistics.maximum[]);
    statistics["unit"] = JSONValue("stored u8 code values; divide by 255 for unit-reflectance");
    j["statistics"] = statistics;
    return j;
}

private void save(string path, JSONValue value)
{
    // Atomic replacement on the same filesystem; no incomplete frame published.
    const temporary = path~".tmp";
    write(temporary,value.toPrettyString());
    rename(temporary,path);
}

/// Execute one manifest as an application, then export completed publications.
JSONValue runPreview(string path, void delegate(string) @safe onProgress = null)
{
    auto q = loadRequest(path);
    auto session = new PreviewSession;
    session.onProgress = onProgress;
    session.run(q);
    auto retained = session.coarse;
    auto detached = session.current;
    const stage = session.current.stage;
    const cancelled = session.cancelled;
    const progress = session.progress.dup;
    session.current = PreviewFrame.init;
    session.coarse = PreviewFrame.init;
    session = null;
    mkdirRecurse(q.output);
    save(buildPath(q.output,"coarse.json"),exportFrame(retained));
    save(buildPath(q.output,"current.json"),exportFrame(detached));
    JSONValue receipt;
    receipt["status"] = JSONValue(cancelled ? "cancelled" : "complete");
    receipt["current_stage"] = JSONValue(stage);
    receipt["progress"] = JSONValue(progress);
    receipt["old_owner_preserved"] = JSONValue(true);
    receipt["max_roi_pixels"] = JSONValue(maxRoiPixels);
    receipt["max_result_payload_bytes"] = JSONValue(maxResultBytes);
    save(buildPath(q.output,"receipt.json"),receipt);
    return receipt;
}

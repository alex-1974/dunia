#!/usr/bin/env python3
"""Independent TIFF/oracle + actual executable qualification, no provider tests.

No DUB global registrations or sibling writes. All generated recipes, packages,
fixtures, output, logs, and candidate snapshot stay in ignored .qualification/.
"""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import struct
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".qualification"
CANDIDATE = "9ba87c56fee4e2a0a16e4a205dea520e9c000032"
VERSIONS = {
    "color-d": "0.4.0", "compression-d": "0.3.0", "containers-d": "0.3.1",
    "error-d": "0.4.2", "imageio-d": "0.1.1", "imagery-d": "0.5.0",
    "mir-algorithm": "3.22.5", "mir-core": "1.7.4", "raster-d": "0.5.5",
    "silly": "1.1.1", "transport-d": "0.2.1",
}


def command(args, cwd=ROOT, timeout=180):
    started = time.monotonic()
    environment = os.environ.copy()
    if str(args[0]) == "dub":
        # Isolate DUB's compiled-artifact cache as well as downloaded sources.
        environment["DUB_HOME"] = str(WORK / "dub-home")
    p = subprocess.run(list(map(str, args)), cwd=cwd, text=True, capture_output=True,
                       timeout=timeout, env=environment)
    return p, time.monotonic() - started


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def tiff(path, w, h, bands, pixels, rows=4):
    """Independent little-endian baseline strip TIFF writer, Python stdlib only.

    No imagery/imageio writer and no same-library roundtrip oracle. Multi-value
    BitsPerSample is intentional: released imageio 0.1.1 rejects RGB here.
    """
    nstrips = (h + rows - 1) // rows
    tags = [(256, 4, w), (257, 4, h), (258, 3, [8] * bands),
            (259, 3, 1), (262, 3, 2 if bands == 3 else 1),
            (273, 4, [0] * nstrips), (277, 3, bands), (278, 4, rows),
            (279, 4, [min(rows, h-y) * w * bands for y in range(0, h, rows)]),
            (284, 3, 1)]
    tags.sort()
    extra = bytearray()
    extra_start = 8 + 2 + len(tags) * 12 + 4
    fields = []
    strip_patch = None
    for tag, typ, values in tags:
        values = values if isinstance(values, list) else [values]
        encoded = struct.pack("<" + ("H" if typ == 3 else "I") * len(values), *values)
        if len(encoded) > 4:
            position = extra_start + len(extra)
            field = struct.pack("<I", position)
            if tag == 273:
                strip_patch = len(extra)
            extra.extend(encoded)
            if len(extra) % 2:
                extra.append(0)
        else:
            field = encoded.ljust(4, b"\0")
        fields.append([tag, typ, len(values), field])
    pixel_start = extra_start + len(extra)
    offsets = [pixel_start + y * w * bands for y in range(0, h, rows)]
    if strip_patch is None:
        next(f for f in fields if f[0] == 273)[3] = struct.pack("<I", offsets[0])
    else:
        extra[strip_patch:strip_patch + 4*nstrips] = struct.pack("<" + "I"*nstrips, *offsets)
    directory = b"".join(struct.pack("<HHI", *f[:3]) + f[3] for f in fields)
    path.write_bytes(b"II\x2a\0\x08\0\0\0" + struct.pack("<H", len(tags)) +
                     directory + b"\0"*4 + extra + bytes(pixels))


def sample(level, x, y):
    # Nontrivial channels, row origins, zero denominators, and masked bright data.
    if (x + 2*y) % 11 == 0:
        red = nir = 0
    else:
        red = (13*x + 7*y + 19*level) % 256
        nir = (5*x + 17*y + 43 + 11*level) % 256
    rgb = [red, (3*x + 23*y + 31) % 256, (29*x + 2*y + 67) % 256]
    return rgb, nir, 0 if (x + 3*y) % 7 == 0 else 255


def fixtures():
    folder = WORK / "fixtures"
    folder.mkdir(parents=True, exist_ok=True)
    levels = []
    for index, (w, h) in enumerate([(19, 13), (10, 7)]):
        rgb, nir, mask = [], [], []
        for y in range(h):
            for x in range(w):
                r, n, m = sample(index, x, y)
                rgb.extend(r); nir.append(n); mask.append(m)
        for role, bands, pixels in [("rgb", 3, rgb), ("nir", 1, nir), ("mask", 1, mask)]:
            tiff(folder / f"{role}-{index}.tif", w, h, bands, pixels)
        levels.append(dict(width=w, height=h, rgb=f"rgb-{index}.tif", nir=f"nir-{index}.tif",
                           mask=f"mask-{index}.tif", grid=f"fixture-grid-{index}",
                           nir_grid=f"fixture-grid-{index}", mask_grid=f"fixture-grid-{index}",
                           revision=f"pixels-mask-{index}-v1", nir_revision=f"pixels-mask-{index}-v1",
                           mask_revision=f"pixels-mask-{index}-v1",
                           affine=[500000, 38/w, 0, 5200000, 0, -26/h]))
    q = dict(schema="dunia-preview-1", source="independent-python-TIFF", revision="fixture-v1",
             roles=["red", "green", "blue", "nearInfrared"], rgb_unit="unit-reflectance",
             nir_unit="unit-reflectance", sample_encoding="u8-divided-by-255",
             presentation="numeric-channels", alpha="absent", nodata="external-binary-mask",
             pixel_interpretation="PixelIsArea", spatial_unit="m", crs="EPSG:32633",
             levels=levels, roi=[3, 1, 9, 7], coarse_target=[9, 6], brightness=0.1,
             contrast=0.25, gamma=2, output_directory="output")
    dump(folder / "preview.json", q)
    return folder, q


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def check_frame(frame, q, index):
    level = q["levels"][index]
    w, h = level["width"], level["height"]
    x, y, rw, rh = q["roi"]
    left, top = x*w//19, y*h//13
    right, bottom = ((x+rw)*w+18)//19, ((y+rh)*h+12)//13
    width, height = right-left, bottom-top
    assert [frame["width"], frame["height"]] == [width, height]
    assert frame["roi"] == [left, top, width, height]
    assert frame["roles"] == q["roles"] and frame["level"] == index
    assert frame["crs"] == q["crs"] and frame["alpha"] == "absent"
    expected_affine = list(level["affine"])
    expected_affine[0] += left*expected_affine[1]
    expected_affine[3] += top*expected_affine[5]
    assert frame["affine"] == expected_affine
    a = expected_affine
    assert frame["extent"] == [a[0], a[3]+height*a[5], a[0]+width*a[1], a[3]]
    assert frame["first_pixel_center"] == [a[0]+a[1]/2, a[3]+a[5]/2]
    assert frame["gsd"] == [a[1], -a[5]]
    included = [[], [], []]
    max_error = spectral_error = 0
    for yy in range(height):
        for xx in range(width):
            rgb, nir, active = sample(index, left+xx, top+yy)
            i = yy*width+xx
            assert frame["validity"][i] == active
            if active:
                for c in range(3):
                    included[c].append(rgb[c])
            for c in range(3):
                original = rgb[c]/255
                if active:
                    bc = f32(min(1, max(0, (original-0.5)*1.25+0.5+0.1)))
                    expected = f32(math.sqrt(bc))  # independent gamma=2 reference
                else:
                    expected = f32(original)
                error = abs(frame["planes"][c][i]-expected)
                max_error = max(error, max_error)
                assert error <= 1e-7, (index, c, i, expected, frame["planes"][c][i])
            actual = frame["vegetation_response"][i]
            if not active or nir+rgb[0] == 0:
                assert actual is None
            else:
                error = abs(actual-(nir-rgb[0])/(nir+rgb[0]))
                spectral_error = max(spectral_error, error)
                assert error <= 5e-16
    stats = frame["statistics"]
    assert stats["included"] == len(included[0])
    assert stats["excluded"] == width*height-len(included[0])
    for c in range(3):
        assert stats["minimum"][c] == min(included[c])
        assert stats["maximum"][c] == max(included[c])
        assert abs(stats["mean"][c]-sum(included[c])/len(included[c])) <= 1e-13
    return width*height, max_error, spectral_error


def run_case(exe, folder, q, name):
    q = copy.deepcopy(q)
    q["output_directory"] = name
    manifest = folder / f"{name}.json"
    dump(manifest, q)
    p, elapsed = command([exe, manifest], timeout=40)
    return p, elapsed, folder / name


def verify(exe, folder, q, baseline=False):
    p, _, output = run_case(exe, folder, q, "released" if baseline else "complete")
    if baseline:
        assert p.returncode == 1 and "unsupportedLayout" in p.stderr, (p.returncode, p.stderr)
        assert not output.exists(), "Released failure must not emit a successful export"
        return {"expected_failure": "released imageio-d 0.1.1: TIFF decode failed: unsupportedLayout"}
    assert p.returncode == 0, p.stderr
    receipt = json.loads(p.stdout)
    assert receipt["current_stage"] == "fine" and receipt["status"] == "complete"
    assert receipt["old_owner_preserved"]
    coarse = json.loads((output / "coarse.json").read_text())
    fine = json.loads((output / "current.json").read_text())
    n1, err1, spectral1 = check_frame(coarse, q, 1)
    n2, err2, spectral2 = check_frame(fine, q, 0)
    assert fine["affine"] == [500006, 2, 0, 5199998, 0, -2]
    assert fine["extent"] == [500006, 5199984, 500024, 5199998]
    assert fine["first_pixel_center"] == [500007, 5199997]
    for checkpoint in ["before-read", "after-read", "after-statistics", "after-presentation", "before-publish"]:
        cancelled = dict(q, cancel_at=f"fine-{checkpoint}")
        p, _, result = run_case(exe, folder, cancelled, f"cancel-{checkpoint}")
        assert p.returncode == 0, p.stderr
        receipt = json.loads(p.stdout)
        assert receipt["status"] == "cancelled" and receipt["current_stage"] == "coarse"
        assert receipt["progress"][-1] == f"fine-{checkpoint}"
        assert json.loads((result / "current.json").read_text()) == coarse
        assert json.loads((result / "coarse.json").read_text()) == coarse
    # Whole-image vs odd-origin ROI, including row stride and original-grid metadata.
    whole_q = dict(q, roi=[0, 0, 19, 13])
    p, _, result = run_case(exe, folder, whole_q, "whole")
    assert p.returncode == 0, p.stderr
    whole = json.loads((result / "current.json").read_text())
    n3, err3, spectral3 = check_frame(whole, whole_q, 0)
    for c in range(3):
        for y in range(7):
            for x in range(9):
                assert fine["planes"][c][y*9+x] == whole["planes"][c][(y+1)*19+x+3]
    negatives = []
    for name, change in [
        ("unit-mismatch", lambda a: a.update(nir_unit="radiance")),
        ("alpha", lambda a: a.update(alpha="straight")),
        ("unknown-role", lambda a: a["roles"].__setitem__(0, "unknown")),
        ("grid-mismatch", lambda a: a["levels"][0].update(nir_grid="different")),
        ("revision-mismatch", lambda a: a["levels"][0].update(mask_revision="different")),
        ("roi-outside", lambda a: a.update(roi=[18, 12, 9, 7])),
        ("overflow", lambda a: a.update(roi=[2**63-1, 1, 9, 7])),
        ("source-budget", lambda a: a["levels"][0].update(width=4096, height=4096)),
        ("gamma-zero", lambda a: a.update(gamma=0)),
        ("contrast", lambda a: a.update(contrast=-2)),
        ("level-extent", lambda a: a["levels"][1]["affine"].__setitem__(1, 4)),
        ("unordered-levels", lambda a: a["levels"].reverse()),
        ("roi-budget", lambda a: a.update(levels=[dict(a["levels"][0], width=129, height=129)], roi=[0,0,129,129])),
        ("missing-role", lambda a: a.pop("roles")),
    ]:
        invalid = copy.deepcopy(q); change(invalid)
        p, _, result = run_case(exe, folder, invalid, name)
        assert p.returncode == 1 and not result.exists(), (name, p.stderr)
        negatives.append(name)
    nonbinary = [sample(0,x,y)[2] for y in range(13) for x in range(19)]
    nonbinary[1*19+3] = 128
    tiff(folder / "nonbinary-mask.tif", 19, 13, 1, nonbinary)
    invalid = copy.deepcopy(q)
    invalid["levels"][0]["mask"] = "nonbinary-mask.tif"
    p, _, result = run_case(exe, folder, invalid, "nonbinary-mask")
    assert p.returncode == 1 and "Validity must be binary" in p.stderr and not result.exists()
    negatives.append("nonbinary-mask")
    # File-size validation precedes opening/parsing a missing/oversized decoder input.
    oversized = folder / "oversized.tif"
    with oversized.open("wb") as f:
        f.truncate(2*1024*1024+1)
    invalid = copy.deepcopy(q)
    invalid["levels"][1]["rgb"] = "oversized.tif"
    p, _, result = run_case(exe, folder, invalid, "file-budget")
    assert p.returncode == 1 and "2 MiB input budget" in p.stderr and not result.exists()
    negatives.append("file-budget")
    p, _ = command([exe, "--assertion-probe"], timeout=40)
    assert p.returncode != 0 and "consumer assertions enabled" in p.stderr, p.stderr
    return {"pixels_checked": n1+n2+n3, "presentation_max_abs_error": max(err1, err2, err3),
            "spectral_max_abs_error": max(spectral1, spectral2, spectral3),
            "presentation_tolerance": 1e-7, "spectral_tolerance": 5e-16,
            "cancellation_checkpoints": 5, "negative_cases": negatives,
            "assertion_probe": "passed", "whole_vs_roi": "exact"}


def prepare_recipe(name, candidate_repo=None, candidate_ref=CANDIDATE):
    folder = WORK / name
    folder.mkdir(parents=True, exist_ok=True)
    dependencies = {"imagery-d": "~>0.5.0", "imageio-d": "~>0.1.1",
                    "raster-d": "~>0.5.5", "transport-d": "~>0.2.1"}
    versions = dict(VERSIONS)
    if candidate_repo:
        vendor = WORK / "vendor" / "imageio-d"
        marker = vendor / ".qualified-source-commit"
        if vendor.exists() and (not marker.exists() or marker.read_text().strip() != candidate_ref):
            raise RuntimeError("Existing provider snapshot differs; select a fresh --work-root")
        if not vendor.exists():
            vendor.mkdir(parents=True)
            # Binary archive stays within this consumer; never run builds in sibling.
            tar_path = WORK / "imageio-candidate.tar"
            with tar_path.open("wb") as f:
                subprocess.run(["git", "-C", str(candidate_repo), "archive", candidate_ref], stdout=f, check=True)
            subprocess.run(["tar", "-xf", str(tar_path), "-C", str(vendor)], check=True)
            marker.write_text(candidate_ref + "\n")
        dependencies["imageio-d"] = {"path": "../vendor/imageio-d"}
        versions["imageio-d"] = {"path": "../vendor/imageio-d"}
    recipe = dict(name=f"dunia-preview-{name}", targetType="executable", targetName="preview",
                  sourcePaths=[os.path.relpath(ROOT / "preview/source", folder)], dependencies=dependencies,
                  buildTypes={"checked-optimized": {"buildOptions": ["optimize", "inline", "debugInfo"]}})
    dump(folder / "dub.json", recipe)
    dump(folder / "dub.selections.json", dict(fileVersion=1, versions=versions))
    # Copy only already-fetched release package sources; this is a private cache,
    # not a version/path override and not a modification of the shared DUB cache.
    cache = folder / ".dub" / "packages"
    if not cache.exists() and (ROOT / ".dub" / "packages").exists():
        shutil.copytree(ROOT / ".dub" / "packages", cache, ignore=shutil.ignore_patterns(".dub"))
    for package, version in VERSIONS.items():
        if candidate_repo and package == "imageio-d":
            continue
        destination = cache / package / version / package
        if destination.exists():
            continue
        for origin in [ROOT / ".dub" / "packages", Path.home() / ".dub" / "packages"]:
            source = origin / package / version / package
            if source.exists():
                shutil.copytree(source, destination, ignore=shutil.ignore_patterns(".dub"))
                break
        else:
            pass # DUB fetches exact selections into this private cache on a fresh machine.
    return folder


def main():
    global WORK
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures-only", action="store_true")
    parser.add_argument("--candidate-repo", type=Path)
    parser.add_argument("--candidate-ref", default=CANDIDATE, help="Exact 40-character provider commit")
    parser.add_argument("--work-root", type=Path, default=WORK, help="Private generated evidence/cache root")
    parser.add_argument("--only-compiler", type=Path, help="One CI compiler: released baseline plus debug/checked-optimized candidate")
    parser.add_argument("--dmd-floor", type=Path)
    parser.add_argument("--dmd-current", type=Path)
    parser.add_argument("--ldc", type=Path)
    args = parser.parse_args()
    if len(args.candidate_ref) != 40 or any(c not in "0123456789abcdef" for c in args.candidate_ref):
        parser.error("--candidate-ref must be an exact lowercase 40-character commit")
    WORK = args.work_root.resolve()
    WORK.mkdir(parents=True, exist_ok=True)
    # Avoid core dumps from the deliberate assertion canary.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    fixtures_dir, q = fixtures()
    if args.fixtures_only:
        print(fixtures_dir / "preview.json")
        return
    if args.only_compiler:
        args.dmd_current = args.only_compiler
    if not args.candidate_repo or (not args.only_compiler and not all([args.dmd_floor, args.dmd_current, args.ldc])):
        parser.error("Qualification requires --candidate-repo, --dmd-floor, --dmd-current and --ldc")
    report = dict(candidate_commit=args.candidate_ref, released_dependencies=VERSIONS,
        source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [*sorted((ROOT/"source").rglob("*.d")), *sorted((ROOT/"preview").rglob("*.d")), Path(__file__).resolve()]}, cells=[])
    baseline = prepare_recipe("released")
    candidate = prepare_recipe("candidate", args.candidate_repo, args.candidate_ref)
    for provider, folder, compiler, kind in [
        ("released", baseline, args.dmd_current, "debug"),
        *[("candidate", candidate, c, b) for c in ([args.only_compiler] if args.only_compiler else [args.dmd_floor, args.dmd_current, args.ldc])
          for b in ["debug", "checked-optimized"]],
    ]:
        print(f"Building {provider} {compiler} {kind}", flush=True)
        p, seconds = command(["dub", "build", "--cache=local", f"--compiler={compiler}",
                              f"--build={kind}", "--force"], cwd=folder)
        label = f"{provider}-{compiler.name}-{hashlib.sha256(str(compiler).encode()).hexdigest()[:10]}-{kind}"
        (WORK / f"{label}.log").write_text(p.stdout+p.stderr)
        assert p.returncode == 0, p.stdout+p.stderr
        version, _ = command([compiler, "--version"])
        description, _ = command(["dub", "describe", "--cache=local"], cwd=folder)
        assert description.returncode == 0, description.stderr
        packages = json.loads(description.stdout)["packages"]
        selected = {pkg["name"]: {"version": pkg["version"], "path": pkg["path"]}
                    for pkg in packages if pkg["name"] in VERSIONS}
        for name, expected in VERSIONS.items():
            if provider == "candidate" and name == "imageio-d":
                assert Path(selected[name]["path"]).resolve() == (WORK / "vendor" / name).resolve()
            else:
                assert selected[name]["version"] == expected
                assert "/packages/" in selected[name]["path"], selected[name]
        checks = verify(folder / "preview", fixtures_dir, q, baseline=provider == "released")
        if provider == "candidate":
            profile, _ = command(["python3", ROOT / "tests/review/subifd.py", folder / "preview", WORK / (label + "-subifd")])
            (WORK / (label + "-subifd.log")).write_text(profile.stdout + profile.stderr)
            assert profile.returncode == 0, profile.stdout + profile.stderr
            checks["subifd_profile"] = "five controls passed"
        report["cells"].append(dict(provider=provider, compiler=str(compiler),
                                    version=version.stdout.splitlines()[0], build=kind,
                                    build_seconds=seconds, selected_packages=selected, **checks))
        dump(WORK / "report.json", report)
        print(f"PASS {label}: {checks}", flush=True)
    report["fixtures_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in sorted(fixtures_dir.glob("*-?.tif"))}
    dump(WORK / "report.json", report)


if __name__ == "__main__":
    main()

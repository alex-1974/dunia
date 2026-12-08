module dunia.preview_cli;

import preview : runPreview;
import std.stdio : stderr, writeln;
import core.sys.posix.sys.resource : rlimit, setrlimit, RLIMIT_AS, RLIMIT_CPU;

int runPreviewCli(string[] args)
{
    // This bounded Linux CLI also contains upstream parser allocations and
    // malformed-container work, before any decoder is entered. No raw pixels.
    rlimit memory = rlimit(768UL * 1024 * 1024, 768UL * 1024 * 1024);
    rlimit cpu = rlimit(30, 30);
    if (setrlimit(RLIMIT_AS, &memory) || setrlimit(RLIMIT_CPU, &cpu))
    {
        stderr.writeln("Cannot establish preview process limits");
        return 1;
    }
    if (args.length == 2 && args[1] == "--assertion-probe")
    {
        // A runtime condition, so -release cannot keep an assert(0) special case.
        assert(args.length == 0, "consumer assertions enabled");
        return 0;
    }
    if (args.length != 2)
    {
        stderr.writeln("Usage: dunia-preview <preview-manifest.json>");
        return 2;
    }
    try
    {
        auto progressLog = stderr;
        writeln(runPreview(args[1], (string point) @safe { progressLog.writeln(point); }).toString());
        return 0;
    }
    catch (Exception e) { stderr.writeln(e.msg); return 1; }
}

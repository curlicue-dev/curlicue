"""How to build and run small programs in each language, inside the sandbox. Compilers are only read, never changed.

Python and web pages are the everyday languages. The others are for the language trial (PLAN.md section 11).
"""
from pathlib import Path

import config

PROGRAMS_X86, PROGRAMS = Path(r"C:\Program Files (x86)"), Path(r"C:\Program Files")
RUST = config.APPS_DIR / "rust" / "bin" / "rustc.exe"
DOTNET = PROGRAMS / "dotnet"


def _newest(folder, pattern="*"):
    found = sorted(folder.glob(pattern), key=lambda p: [int(n) if n.isdigit() else 0 for n in p.name.split(".")]) if folder.exists() else []
    return found[-1] if found else None


def _msvc():
    """Folders of the C++ compiler and the Windows SDK, or None."""
    tools = next((t for y in sorted((PROGRAMS_X86 / "Microsoft Visual Studio").glob("*/*/VC/Tools/MSVC"), reverse=True) if (t := _newest(y))), None)
    kit = PROGRAMS_X86 / "Windows Kits" / "10"
    version = _newest(kit / "Lib", "10.*")
    if not tools or not version:
        return None
    libraries = [tools / "lib" / "x64", version / "ucrt" / "x64", version / "um" / "x64"]
    includes = [tools / "include", *(kit / "Include" / version.name / part for part in ("ucrt", "um", "shared"))]
    return {"bin": tools / "bin" / "Hostx64" / "x64", "env": {"LIB": ";".join(map(str, libraries)), "INCLUDE": ";".join(map(str, includes))}}


def _dotnet():
    sdk, runtime = _newest(DOTNET / "sdk", "*.*.*"), _newest(DOTNET / "shared" / "Microsoft.NETCore.App")
    pack = _newest(DOTNET / "packs" / "Microsoft.NETCore.App.Ref")
    if not sdk or not runtime or not pack:
        return None
    references = next((pack / "ref").glob("net*"), None)
    return {"csc": sdk / "Roslyn" / "bincore" / "csc.dll", "references": references, "runtime": runtime.name} if references else None


def available():
    """The languages whose tools are on this computer."""
    found = ["python", "page"]
    if _msvc():
        found.append("cpp")
        if RUST.exists():
            found.append("rust")
    if _dotnet():
        found.append("csharp")
    return found


def commands(language, source, folder):
    """The steps that build and run one source file: a list of (program, arguments, extra environment)."""
    source, folder = Path(source), Path(folder)
    output = folder / (source.stem + ".exe")
    if language == "python":
        return [(config.SANDBOX_PYTHON, [str(source)], {})]
    if language == "cpp":
        tools = _msvc()
        return [(tools["bin"] / "cl.exe", ["/nologo", "/std:c++20", "/EHsc", "/utf-8", "/W3", str(source), f"/Fo{folder / source.stem}.obj", f"/Fe{output}"], tools["env"]), (output, [], {})]
    if language == "rust":
        tools = _msvc()
        return [(RUST, ["--edition", "2021", "-C", f"linker={tools['bin'] / 'link.exe'}", "-o", str(output), str(source)], tools["env"]), (output, [], {})]
    if language == "csharp":
        net, library = _dotnet(), output.with_suffix(".dll")
        settings = folder / f"{source.stem}.runtimeconfig.json"
        settings.write_text('{"runtimeOptions": {"tfm": "net%s", "framework": {"name": "Microsoft.NETCore.App", "version": "%s"}}}'
                            % (".".join(net["runtime"].split(".")[:2]), net["runtime"]), "utf-8")
        usings = folder / f"{source.stem}.usings.cs"
        usings.write_text("".join(f"global using {n};\n" for n in ("System", "System.Collections.Generic", "System.IO", "System.Linq", "System.Text")), "utf-8")
        quiet = {"DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_NOLOGO": "1", "DOTNET_EnableDiagnostics": "0"}
        references = [f"/r:{f}" for f in sorted(net["references"].glob("*.dll"))]
        response = folder / f"{source.stem}.rsp"
        response.write_text("\n".join(f'"{r}"' for r in references), "utf-8")
        return [(DOTNET / "dotnet.exe", ["exec", str(net["csc"]), "/nologo", "/noconfig", "/langversion:latest", "/nullable:disable", f"/out:{library}", f"@{response}", str(usings), str(source)], quiet),
                (DOTNET / "dotnet.exe", ["exec", str(library)], quiet)]
    raise ValueError(language)

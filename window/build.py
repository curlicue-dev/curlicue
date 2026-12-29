"""Builds Curlicue.exe, the window, with the C# compiler that is part of Windows. Only needed after a change of Window.cs: python window/build.py
The three DLLs come from Microsoft's package Microsoft.Web.WebView2 1.0.4443.33 (nuget.org), unchanged."""
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPILER = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")


def build(to=HERE / "Curlicue.exe"):
    parts = [f"/r:{HERE / name}" for name in ("Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll")]
    subprocess.run([str(COMPILER), "/nologo", "/target:winexe", "/platform:x64", "/optimize+", f"/win32icon:{HERE.parent / 'ui' / 'curlicue.ico'}", f"/out:{to}", *parts, str(HERE / "Window.cs")], check=True)


if __name__ == "__main__":
    build()

// The window of Curlicue. It shows the pages that the app serves on this PC, and nothing else.
// Curlicue.exe <address> <folder for its data> [left,top: for tests, a place away from the screen]
using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.IO; using System.Reflection; using System.Runtime.InteropServices; using System.Threading.Tasks; using System.Windows.Forms;
using Microsoft.Web.WebView2.Core; using Microsoft.Web.WebView2.WinForms;
[assembly: AssemblyTitle("Curlicue")] [assembly: AssemblyProduct("Curlicue")] [assembly: AssemblyDescription("Curlicue")] [assembly: AssemblyVersion("1.0.0.0")]
class Window : Form {
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr window, int what, ref int value, int size);
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)] static extern int SetCurrentProcessExplicitAppUserModelID(string id);
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr kind);
    readonly WebView2 view = new WebView2(); readonly Uri home; readonly string folder; readonly bool away; bool full; float sharp = 1; FormBorderStyle border; FormWindowState state;
    bool lost; static readonly string[] Unwanted = { "back", "forward", "reload", "saveAs", "print", "share", "createQrCode", "webCapture", "inspectElement", "other" };
    const string Lost = "<!doctype html><meta charset=utf-8><title>Curlicue</title><body style='margin:0;height:100vh;display:grid;place-content:center;text-align:center;background:#161411;color:#f4efe4;font:18px Segoe UI,sans-serif'><h1 style='font:500 40px Constantia,Georgia,serif;margin:0 0 12px'>Curlicue has stopped.</h1><p style='margin:0;color:#c4bcab'>Close this window and open Curlicue again.</p>";
    Window(string address, string data, string place) {
        home = new Uri(address); folder = data; away = place != null; Text = "Curlicue"; BackColor = Color.FromArgb(22, 20, 17); 
        Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location); StartPosition = FormStartPosition.Manual;
        using (var g = Graphics.FromHwnd(IntPtr.Zero)) sharp = g.DpiX / 96f; MinimumSize = new Size((int)(420 * sharp), (int)(420 * sharp)); Place(); if (away) { var at = place.Split(','); WindowState = FormWindowState.Normal; Location = new Point(int.Parse(at[0]), int.Parse(at[1])); }
        view.Dock = DockStyle.Fill; view.DefaultBackgroundColor = BackColor; view.KeyDown += (s, e) => { if (e.KeyCode == Keys.F11) { e.Handled = true; Full(!full); } if (e.Control && !e.Alt && (e.KeyCode == Keys.P || e.KeyCode == Keys.S)) e.Handled = true; /* a printed or saved page would carry the address */ }; Controls.Add(view); Load += async (s, e) => await Begin();
    }
    string Note { get { return Path.Combine(folder, "place.txt"); } }
    /// Where it was the last time, if that is still on a screen. Otherwise in the middle, 1440 x 900 or what fits.
    void Place() {
        var room = Screen.PrimaryScreen.WorkingArea; int w = Math.Min((int)(1440 * sharp), room.Width * 94 / 100), h = Math.Min((int)(900 * sharp), room.Height * 94 / 100);
        Bounds = new Rectangle(room.X + (room.Width - w) / 2, room.Y + (room.Height - h) / 2, w, h);
        try {
            var n = Array.ConvertAll(File.ReadAllText(Note).Split(' '), int.Parse); var was = new Rectangle(n[0], n[1], n[2], n[3]); var seen = Rectangle.Intersect(was, Screen.FromRectangle(was).WorkingArea);
            if (was.Width >= 300 && was.Height >= 300 && seen.Width > 200 && seen.Height > 200) Bounds = was; if (n[4] == 1) WindowState = FormWindowState.Maximized;
        } catch (Exception) { }                                  // the first time, or the note is damaged
    }
    protected override void OnFormClosing(FormClosingEventArgs e) {
        if (full) Full(false); var b = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
        if (!away) try { File.WriteAllText(Note, string.Join(" ", b.X, b.Y, b.Width, b.Height, WindowState == FormWindowState.Maximized ? 1 : 0)); } catch (Exception) { }
        base.OnFormClosing(e);
    }
    /// The app presses F11 for its button, see harness/taskbar.py
    protected override void WndProc(ref Message m) { if (m.Msg == 0x100 && m.WParam.ToInt64() == 0x7A) { Full(!full); return; } base.WndProc(ref m); }
    protected override bool ShowWithoutActivation { get { return away; } }
    protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); int dark = 1; DwmSetWindowAttribute(Handle, 20, ref dark, 4); }
    bool Ours(string address) { Uri u; return Uri.TryCreate(address, UriKind.Absolute, out u) && u.Scheme == home.Scheme && u.Host == home.Host && u.Port == home.Port; }
    static void Outside(string address) { Uri u; if (Uri.TryCreate(address, UriKind.Absolute, out u) && (u.Scheme == "https" || u.Scheme == "http")) Process.Start(new ProcessStartInfo(u.AbsoluteUri) { UseShellExecute = true }); }
    async Task Begin() {
        try {
            var made = await CoreWebView2Environment.CreateAsync(null, folder, new CoreWebView2EnvironmentOptions("--autoplay-policy=no-user-gesture-required --disable-features=msEdgeSidebarV2,Translate"));
            await view.EnsureCoreWebView2Async(made); var web = view.CoreWebView2; var set = web.Settings;
            set.AreDevToolsEnabled = false; set.IsStatusBarEnabled = false; set.IsBuiltInErrorPageEnabled = false; set.IsPasswordAutosaveEnabled = false; set.IsGeneralAutofillEnabled = false; set.AreHostObjectsAllowed = false; set.IsWebMessageEnabled = false; set.IsSwipeNavigationEnabled = false;
            web.DocumentTitleChanged += (s, e) => { Text = string.IsNullOrWhiteSpace(web.DocumentTitle) ? "Curlicue" : web.DocumentTitle; };
            web.ContainsFullScreenElementChanged += (s, e) => Full(web.ContainsFullScreenElement);
            web.NavigationStarting += (s, e) => { if (!Ours(e.Uri) && e.Uri != "about:blank" && !(lost && e.Uri.StartsWith("data:"))) { e.Cancel = true; if (e.IsUserInitiated) Outside(e.Uri); } };
            web.NewWindowRequested += (s, e) => { if (Ours(e.Uri)) return; e.Handled = true; if (e.IsUserInitiated) Outside(e.Uri); };
            // Only our own pages listen, and only after a click on the microphone. What a model wrote is shown in a sealed frame and never gets this far.
            web.PermissionRequested += (s, e) => { var kind = e.PermissionKind; e.State = Ours(e.Uri) && (kind == CoreWebView2PermissionKind.Microphone || kind == CoreWebView2PermissionKind.ClipboardRead || kind == CoreWebView2PermissionKind.MultipleAutomaticDownloads || kind == CoreWebView2PermissionKind.Notifications) ? CoreWebView2PermissionState.Allow : CoreWebView2PermissionState.Deny; };
            // No page of the browser with an address on it: neither when the app has ended, nor in the menu of the right button
            web.NavigationCompleted += (s, e) => { if (e.IsSuccess || lost || e.WebErrorStatus == CoreWebView2WebErrorStatus.OperationCanceled) return; lost = true; web.NavigateToString(Lost); };
            web.ContextMenuRequested += (s, e) => { for (int i = e.MenuItems.Count - 1; i >= 0; i--) if (Array.IndexOf(Unwanted, e.MenuItems[i].Name) >= 0) e.MenuItems.RemoveAt(i); };
            web.ProcessFailed += (s, e) => { if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited) Environment.Exit(3); if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) web.Reload(); };
            web.WindowCloseRequested += (s, e) => Close(); web.Navigate(home.AbsoluteUri);
        } catch (Exception problem) { Console.Error.WriteLine(problem); Environment.Exit(3); }          // the app takes the Edge window then
    }
    void Full(bool on) {
        if (on == full) return; full = on; if (view.CoreWebView2 != null) { var told = view.CoreWebView2.ExecuteScriptAsync("window.dispatchEvent(new CustomEvent('window-full', { detail: " + (on ? "true" : "false") + " }))"); }
        if (away) return;
        if (on) { border = FormBorderStyle; state = WindowState; WindowState = FormWindowState.Normal; FormBorderStyle = FormBorderStyle.None; WindowState = FormWindowState.Maximized; }
        else { FormBorderStyle = border; WindowState = state; }
    }
    [STAThread] static int Main(string[] args) {
        if (args.Length < 2) return 2;
        try { SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch (EntryPointNotFoundException) { }
        SetCurrentProcessExplicitAppUserModelID("Curlicue.LocalAI"); Application.EnableVisualStyles(); Application.Run(new Window(args[0], args[1], args.Length > 2 ? args[2] : null)); return 0;
    }
}

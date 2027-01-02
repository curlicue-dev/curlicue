// The eyes and hands of the Computer side on the screen: reads windows through UI Automation, moves the mouse and types. harness/desk.py starts it and talks to it, one line of JSON each way.
// Windows compiles this itself, so it keeps to C# 5. It decides nothing about what is allowed: that is done before, in Python.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using System.Windows.Forms;

public static class Desk {
  [StructLayout(LayoutKind.Sequential)] struct POINT { public int X, Y; }
  [StructLayout(LayoutKind.Sequential)] struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] struct MOUSE { public int dx, dy; public uint data, flags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Sequential)] struct KEY { public ushort vk, scan; public uint flags, time; public IntPtr extra; }
  [StructLayout(LayoutKind.Explicit)] struct BOTH { [FieldOffset(0)] public MOUSE m; [FieldOffset(0)] public KEY k; }
  [StructLayout(LayoutKind.Sequential)] struct INPUT { public uint type; public BOTH u; }
  delegate bool Each(IntPtr window, IntPtr more);
  [DllImport("user32.dll", SetLastError = true)] static extern uint SendInput(uint n, INPUT[] what, int size);
  [DllImport("user32.dll")] static extern bool GetCursorPos(out POINT p);
  [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr w);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr w, int how);
  [DllImport("user32.dll")] static extern bool IsIconic(IntPtr w);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr w);
  [DllImport("user32.dll")] static extern bool EnumWindows(Each each, IntPtr more);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr w, StringBuilder text, int most);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr w, StringBuilder text, int most);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w, out uint pid);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr w, out RECT r);
  [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(POINT p);
  [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr w, uint what);
  [DllImport("user32.dll")] static extern int GetWindowLong(IntPtr w, int what);
  [DllImport("user32.dll")] static extern bool SetWindowDisplayAffinity(IntPtr w, uint how);
  [DllImport("user32.dll")] static extern IntPtr SetThreadDpiAwarenessContext(IntPtr how);
  [DllImport("user32.dll")] static extern short VkKeyScan(char c);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr w, uint what, IntPtr a, StringBuilder b, uint how, uint ms, out IntPtr done);
  [DllImport("user32.dll")] static extern uint GetDpiForWindow(IntPtr w);
  [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr w, uint how);
  [DllImport("shcore.dll")] static extern int GetDpiForMonitor(IntPtr m, int kind, out uint x, out uint y);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr w, uint what, IntPtr a, IntPtr b, uint how, uint ms, out IntPtr done);
  [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr w, int what, out int value, int size);

  static readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 60000000 };
  static readonly List<AutomationElement> seen = new List<AutomationElement>();
  static IntPtr target = IntPtr.Zero;
  static POINT left; static bool placed;                          // where our own last move left the mouse
  static int mine;                                               // the process of Curlicue: its windows are never touched
  static readonly object talking = new object();
  static StreamWriter say;
  static Pill pill;

  public static void Run(int owner) {
    mine = owner;
    say = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true };
    var work = new Thread(Loop);
    work.SetApartmentState(ApartmentState.MTA);
    work.Start(); work.Join();
  }

  static void Tell(object what) { lock (talking) say.WriteLine(json.Serialize(what)); }

  static void Loop() {
    SetThreadDpiAwarenessContext(new IntPtr(-4));
    var hear = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
    Tell(new { ready = true });
    string line;
    while ((line = hear.ReadLine()) != null) {
      Dictionary<string, object> answer;
      try {
        var d = json.Deserialize<Dictionary<string, object>>(line);
        answer = Do(d) ?? new Dictionary<string, object>();
      } catch (ElementNotAvailableException) { answer = Bad("That is not on the screen any more. Look at the window again."); }
      catch (Problem error) { answer = Bad(error.Message); }
      catch (Exception error) { answer = Bad("The screen did not answer: " + error.Message); }
      Tell(answer);
    }
    if (pill != null) pill.End();
  }

  class Problem : Exception { public Problem(string why) : base(why) { } }
  static Dictionary<string, object> Bad(string why) { return new Dictionary<string, object> { { "problem", why } }; }
  static string Text(Dictionary<string, object> d, string key) { object v; return d.TryGetValue(key, out v) && v != null ? v.ToString() : ""; }
  static int Number(Dictionary<string, object> d, string key, int or) { object v; return d.TryGetValue(key, out v) && v != null ? Convert.ToInt32(v) : or; }
  static bool Yes(Dictionary<string, object> d, string key) { object v; return d.TryGetValue(key, out v) && v is bool && (bool)v; }

  static Dictionary<string, object> Do(Dictionary<string, object> d) {
    switch (Text(d, "do")) {
      case "windows": return new Dictionary<string, object> { { "windows", Windows().Select(About).ToList() } };
      case "see": return See(d);
      case "front": return Front(new IntPtr(Convert.ToInt64(d["window"])));
      case "click": return Click(d);
      case "type": return Type(d);
      case "keys": return Keys(Text(d, "keys"));
      case "scroll": return Scroll(d);
      case "drag": return Drag(d);
      case "shot": return Shot(Number(d, "wide", 1280));
      case "grid": return Grid();
      case "mouse": { POINT p; GetCursorPos(out p); return new Dictionary<string, object> { { "moved", Moved() }, { "x", p.X }, { "y", p.Y } }; }
      case "mine": { GetCursorPos(out left); placed = true; return null; }
      case "pill": Show(Text(d, "text"), Yes(d, "on"), Yes(d, "ask")); return null;
      case "at": return At(Place(d, "n", "x", "y"));
    }
    throw new Problem("That is not known.");
  }

  // ---------------------------------------------------------------- windows
  static string Title(IntPtr w) { var t = new StringBuilder(400); GetWindowText(w, t, 400); return t.ToString(); }
  static string Class(IntPtr w) { var t = new StringBuilder(200); GetClassName(w, t, 200); return t.ToString(); }
  static int Owner(IntPtr w) { uint pid; GetWindowThreadProcessId(w, out pid); return (int)pid; }
  static string Program(int pid) { try { using (var p = Process.GetProcessById(pid)) return p.ProcessName; } catch { return ""; } }
  static bool Own(IntPtr w) {                                      // the windows of Curlicue, in its own program or in Edge
    int pid = Owner(w); string name = Program(pid).ToLower();
    return pid == mine || pid == Process.GetCurrentProcess().Id || name == "curlicue" || name == "msedge" && Title(w).StartsWith("Curlicue");
  }

  static bool Shown(IntPtr w) {
    int hidden; RECT r;
    if (!IsWindowVisible(w) || DwmGetWindowAttribute(w, 14, out hidden, 4) == 0 && hidden != 0) return false;      // some are there and cloaked
    return IsIconic(w) || GetWindowRect(w, out r) && r.R - r.L > 20 && r.B - r.T > 10;
  }

  static List<IntPtr> Windows() {
    var all = new List<IntPtr>();
    EnumWindows((w, _) => {
      if (Shown(w) && Title(w).Length > 0 && (GetWindowLong(w, -20) & 0x80) == 0 && Class(w) != "Progman" && Owner(w) != Process.GetCurrentProcess().Id) all.Add(w);
      return true;
    }, IntPtr.Zero);
    return all;
  }

  static Dictionary<string, object> About(IntPtr w) {
    int pid = Owner(w);
    return new Dictionary<string, object> { { "window", w.ToInt64() }, { "title", Title(w) }, { "program", Program(pid) }, { "class", Class(w) }, { "small", IsIconic(w) }, { "front", w == GetForegroundWindow() }, { "own", Own(w) } };
  }

  static Dictionary<string, object> Front(IntPtr w) {
    if (!IsWindowVisible(w)) throw new Problem("That window is gone.");
    if (IsIconic(w)) ShowWindow(w, 9);
    for (int i = 0; i < 4 && GetForegroundWindow() != w; i++) {
      if (i > 0) Send(Press(0x12, false), Press(0x12, true));        // Windows lets a program change the window in front only after a key
      SetForegroundWindow(w);
      Thread.Sleep(120);
    }
    if (GetForegroundWindow() != w) throw new Problem("Windows did not bring that window to the front.");
    target = w;
    return null;
  }

  // ---------------------------------------------------------------- seeing
  static readonly Dictionary<ControlType, string> Names = new Dictionary<ControlType, string> {
    { ControlType.Button, "button" }, { ControlType.SplitButton, "button" }, { ControlType.Hyperlink, "link" }, { ControlType.Edit, "field" }, { ControlType.Document, "text area" }, { ControlType.CheckBox, "tick box" }, { ControlType.RadioButton, "choice" },
    { ControlType.ComboBox, "list to choose from" }, { ControlType.MenuItem, "menu" }, { ControlType.TabItem, "tab" }, { ControlType.ListItem, "item" }, { ControlType.TreeItem, "item" }, { ControlType.DataItem, "row" }, { ControlType.Slider, "slider" }, { ControlType.Spinner, "number" }, { ControlType.Text, "text" }, { ControlType.Image, "picture" }, { ControlType.HeaderItem, "column" }, { ControlType.Custom, "part" }, { ControlType.Group, "group" }, { ControlType.Pane, "button" } };

  static Dictionary<string, object> See(Dictionary<string, object> d) {
    IntPtr w = GetForegroundWindow();
    if (w == IntPtr.Zero || Own(w) || Class(w) == "Progman") w = Windows().FirstOrDefault(o => !Own(o) && !IsIconic(o));      // the one below ours
    if (w == IntPtr.Zero || !IsWindowVisible(w)) throw new Problem("No window is in front. Open a program, or name a window.");
    target = w;
    var about = About(w); RECT all; GetWindowRect(w, out all);
    about["x"] = all.L; about["y"] = all.T; about["w"] = all.R - all.L; about["h"] = all.B - all.T;
    seen.Clear();
    int pid = Owner(w), most = Number(d, "most", 400);
    var roots = new List<IntPtr>();
    EnumWindows((o, _) => {                                       // from the top down: menus and small windows that lie over it belong to it
      if (o == w) return false;
      if (Owner(o) == pid && Shown(o)) roots.Add(o);
      return true;
    }, IntPtr.Zero);
    roots.Add(w);
    var ask = new CacheRequest { TreeScope = TreeScope.Element, AutomationElementMode = AutomationElementMode.Full, TreeFilter = Automation.ControlViewCondition };
    foreach (var p in new[] { AutomationElement.NameProperty, AutomationElement.ControlTypeProperty, AutomationElement.BoundingRectangleProperty, AutomationElement.IsEnabledProperty, AutomationElement.IsPasswordProperty, AutomationElement.HasKeyboardFocusProperty, AutomationElement.HelpTextProperty, AutomationElement.AutomationIdProperty, AutomationElement.ClassNameProperty, AutomationElement.NativeWindowHandleProperty, AutomationElement.IsKeyboardFocusableProperty,
      AutomationElement.IsInvokePatternAvailableProperty, TogglePattern.ToggleStateProperty, SelectionItemPattern.IsSelectedProperty, ExpandCollapsePattern.ExpandCollapseStateProperty }) ask.Add(p);
    var wanted = new AndCondition(new PropertyCondition(AutomationElement.IsOffscreenProperty, false), new OrCondition(Names.Keys.Select(t => (Condition)new PropertyCondition(AutomationElement.ControlTypeProperty, t)).ToArray()));
    var things = new List<object>(); var once = new HashSet<string>();
    foreach (var root in roots) {
      AutomationElementCollection found;
      RECT r; GetWindowRect(root, out r);
      try { using (ask.Activate()) found = AutomationElement.FromHandle(root).FindAll(TreeScope.Descendants, wanted); } catch (ElementNotAvailableException) { continue; }
      foreach (AutomationElement e in found) {
        if (things.Count >= most) break;
        var c = e.Cached; var b = c.BoundingRectangle; var type = c.ControlType;
        if (b.IsEmpty || b.Width < 3 || b.Height < 3 || b.Right <= r.L || b.Bottom <= r.T || b.Left >= r.R || b.Top >= r.B) continue;
        string name = (c.Name ?? "").Trim(), value = !c.IsPassword && Holds.Contains(type) ? Value(e) : "";      // asked for with the rest, a password field would stop it all
        bool can = (bool)e.GetCachedPropertyValue(AutomationElement.IsInvokePatternAvailableProperty);
        if (type == ControlType.Pane && ((c.ClassName ?? "").IndexOf("button", StringComparison.OrdinalIgnoreCase) < 0 || name.Length == 0)) continue;      // older programs do not say what their buttons are
        if (type == ControlType.Button && Bars.IsMatch(c.AutomationId ?? "")) continue;
        if (type == ControlType.MenuItem && InTitle(e)) continue;      // the menu behind the small picture: a model took it for a button
        if (type == ControlType.Pane || type == ControlType.Button) Older(e, ref name);
        if (type == ControlType.ComboBox && value.Length == 0) value = Picked(e);
        if (name.Length == 0) name = (c.HelpText ?? "").Trim();
        if ((type == ControlType.Custom || type == ControlType.Group || type == ControlType.Image) && (!can || name.Length == 0)) continue;
        if (type == ControlType.Text && name.Length == 0) continue;
        if (value.Length == 0 && type == ControlType.Edit && !c.IsPassword) value = Whole(e, 300);
        if (value.Length > 0 && value == name) name = "";         // some programs call a field like what it holds
        string kind = Names[type]; bool? ticked = null;
        if (type == ControlType.Pane || type == ControlType.Button) Ticks(e, ref kind, ref ticked);
        var row = new Dictionary<string, object> { { "type", kind }, { "name", Cut(name, 300) }, { "x", (int)b.X }, { "y", (int)b.Y }, { "w", (int)b.Width }, { "h", (int)b.Height } };
        if (c.IsPassword) row["secret"] = true;                     // and its value is never read
        else if (!string.IsNullOrEmpty(value) && value != name) row["value"] = Cut(value, type == ControlType.Document ? 3000 : 300);
        else if (type == ControlType.Document || type == ControlType.Edit) { string said = Whole(e, 3000); if (said.Length > 0 && said != name) row["value"] = said; }
        if (!c.IsEnabled) row["off"] = true;
        if (c.HasKeyboardFocus) row["focus"] = true;
        var tick = e.GetCachedPropertyValue(TogglePattern.ToggleStateProperty, true); if (tick is ToggleState) row["on"] = (ToggleState)tick == ToggleState.On;
        if (ticked.HasValue) row["on"] = ticked.Value;
        var chosen = e.GetCachedPropertyValue(SelectionItemPattern.IsSelectedProperty, true); if (chosen is bool && (bool)chosen) row["on"] = true;
        if (!once.Add(type.Id + " " + name + " " + b)) continue;      // an open list is found twice: as a window, and as a part of its field
        seen.Add(e); row["n"] = seen.Count; things.Add(row);
      }
    }
    about["things"] = things;
    return about;
  }

  static readonly HashSet<ControlType> Holds = new HashSet<ControlType> { ControlType.Edit, ControlType.Document, ControlType.ComboBox, ControlType.Spinner, ControlType.Slider };
  static bool InTitle(AutomationElement e) {
    try { for (int n = 0; n < 3 && e != null; n++) { if (e.Current.ControlType == ControlType.TitleBar || e.Current.AutomationId == "SystemMenuBar" || e.Current.AutomationId == "TitleBar") return true; e = TreeWalker.RawViewWalker.GetParent(e); } } catch { }
    return false;
  }
  // MEASURED: in an older program a button was called like the label before it ("Save draft" was "Priority:"). Its own window knows better.
  static void Older(AutomationElement e, ref string name) {
    try {
      var w = new IntPtr(e.Cached.NativeWindowHandle);
      if (w == IntPtr.Zero || Class(w).IndexOf("button", StringComparison.OrdinalIgnoreCase) < 0) return;
      var t = new StringBuilder(300); GetWindowText(w, t, 300);
      string own = t.ToString().Replace("&&", "\u0001").Replace("&", "").Replace("\u0001", "&").Trim();
      if (own.Length > 0) name = own;
    } catch { }
  }
  static void Ticks(AutomationElement e, ref string kind, ref bool? ticked) {      // older boxes to tick say what they are only in their style
    try {
      var w = new IntPtr(e.Cached.NativeWindowHandle); IntPtr on;
      if (w == IntPtr.Zero || Class(w).IndexOf("button", StringComparison.OrdinalIgnoreCase) < 0) return;
      int how = GetWindowLong(w, -16) & 0xF;
      if (how != 2 && how != 3 && how != 5 && how != 6 && how != 4 && how != 9) return;
      kind = how == 4 || how == 9 ? "choice" : "tick box";
      if (SendMessageTimeout(w, 0xF0, IntPtr.Zero, IntPtr.Zero, 2, 300, out on) != IntPtr.Zero) ticked = on.ToInt64() == 1;
    } catch { }
  }
  static string Picked(AutomationElement e) {                       // what an older list to choose from has chosen
    try {
      var w = new IntPtr(e.Cached.NativeWindowHandle); IntPtr done; var t = new StringBuilder(300);
      if (w != IntPtr.Zero && Class(w).IndexOf("combo", StringComparison.OrdinalIgnoreCase) >= 0) SendMessageTimeout(w, 0x000D, (IntPtr)300, t, 2, 300, out done);
      return t.ToString().Trim();
    } catch { return ""; }
  }
  static string Value(AutomationElement e) { try { object p; if (e.TryGetCurrentPattern(ValuePattern.Pattern, out p)) return ((ValuePattern)p).Current.Value ?? ""; } catch { } return ""; }
  static readonly System.Text.RegularExpressions.Regex Bars = new System.Text.RegularExpressions.Regex("^(Vertical|Horizontal)?(Small|Large)(Decre|Incre)|^(Up|Down)(Page|Button)");      // the arrows of a scroll bar: scroll does that
  static string Cut(string text, int most) { return text.Length > most ? text.Substring(0, most) + "…" : text; }
  static string Whole(AutomationElement e, int most) {
    try { object p; if (e.TryGetCurrentPattern(TextPattern.Pattern, out p)) { var visible = ((TextPattern)p).GetVisibleRanges(); return Cut(string.Join("\n", visible.Select(v => v.GetText(most))).Replace("\r\n", "\n").Replace("\r", "\n").Trim(), most); } } catch { }
    return "";
  }

  static AutomationElement Thing(int n) {
    if (n < 1 || n > seen.Count) throw new Problem("There is no number " + n + ". Look at the window again.");
    return seen[n - 1];
  }

  // ---------------------------------------------------------------- the mouse
  static bool Moved() { POINT p; GetCursorPos(out p); return placed && (Math.Abs(p.X - left.X) > 12 || Math.Abs(p.Y - left.Y) > 12); }
  static void Check() {                                            // whoever moves the mouse has it
    if (Moved()) throw new Problem("USER");
  }
  static void Ready() {                                            // the window that was seen comes to the front, and Curlicue's own stays out of it
    Check();
    IntPtr front = GetForegroundWindow();
    if (front != target && Owner(front) != Owner(target) && target != IntPtr.Zero && IsWindowVisible(target)) Front(target);
    if (Own(GetForegroundWindow())) throw new Problem("Only the window of Curlicue is open. Open a program first.");
  }
  static INPUT Button(uint flags, int data) { return new INPUT { type = 0, u = new BOTH { m = new MOUSE { flags = flags, data = unchecked((uint)data) } } }; }
  static void Send(params INPUT[] what) { if (SendInput((uint)what.Length, what, Marshal.SizeOf(typeof(INPUT))) != what.Length) throw new Problem("Windows did not let it through. The window may belong to a program with more rights, or the screen is locked."); }

  static void Glide(int x, int y) {                                // so that the user can follow it
    POINT p; GetCursorPos(out p);
    double far = Math.Sqrt(Math.Pow(x - p.X, 2) + Math.Pow(y - p.Y, 2)); int steps = Math.Max(4, Math.Min(22, (int)(far / 40)));
    for (int i = 1; i <= steps; i++) {
      double t = (double)i / steps, s = t * t * (3 - 2 * t);
      left = new POINT { X = (int)Math.Round(p.X + (x - p.X) * s), Y = (int)Math.Round(p.Y + (y - p.Y) * s) };
      SetCursorPos(left.X, left.Y);
      Thread.Sleep(9);
      if (i < steps) { placed = true; if (Moved()) throw new Problem("USER"); }
    }
    GetCursorPos(out left); placed = true;
  }

  // MEASURED at 150%: the rows of a list in an older program come in their size without magnification, so "High" was a click on "Normal"
  static System.Windows.Rect Magnified(System.Windows.Rect b) {
    try {
      var w = WindowFromPoint(new POINT { X = (int)b.X + 1, Y = (int)b.Y + 1 });
      string kind = Class(w); uint own = GetDpiForWindow(w), real = GetDpiForMonitorOf(w); RECT r;
      if (own == 0 || real <= own || (kind.IndexOf("LBox", StringComparison.OrdinalIgnoreCase) < 0 && kind.IndexOf("LISTBOX", StringComparison.OrdinalIgnoreCase) < 0) || !GetWindowRect(w, out r)) return b;
      double by = (double)real / own;
      return new System.Windows.Rect(r.L + (b.X - r.L) * by, r.T + (b.Y - r.T) * by, b.Width * by, b.Height * by);
    } catch (EntryPointNotFoundException) { return b; }
  }
  static uint GetDpiForMonitorOf(IntPtr w) { uint x, y; return GetDpiForMonitor(MonitorFromWindow(w, 2), 0, out x, out y) == 0 ? y : 0; }

  static POINT Place(Dictionary<string, object> d, string n, string x, string y) {
    if (d.ContainsKey(n) && d[n] != null) {
      var e = Thing(Number(d, n, 0)); var b = e.Current.BoundingRectangle;
      if (b.IsEmpty || e.Current.IsOffscreen) { object p; if (e.TryGetCurrentPattern(ScrollItemPattern.Pattern, out p)) { ((ScrollItemPattern)p).ScrollIntoView(); Thread.Sleep(200); b = e.Current.BoundingRectangle; } }
      if (b.IsEmpty || double.IsInfinity(b.X)) throw new Problem("That is not visible now. Scroll to it, or look at the window again.");
      if (e.Current.ControlType == ControlType.ListItem) b = Magnified(b);
      return new POINT { X = (int)(b.X + Math.Min(b.Width / 2, e.Current.ControlType == ControlType.Document ? b.Width / 2 : 400)), Y = (int)(b.Y + b.Height / 2) };
    }
    var s = Screen.PrimaryScreen.Bounds;                            // in thousandths of the main screen
    return new POINT { X = s.X + Number(d, x, 500) * (s.Width - 1) / 1000, Y = s.Y + Number(d, y, 500) * (s.Height - 1) / 1000 };
  }

  static Dictionary<string, object> At(POINT p) {                  // what a click there would hit
    var found = About(GetAncestor(WindowFromPoint(p), 2)); string name = "", type = "";
    try { var e = AutomationElement.FromPoint(new System.Windows.Point(p.X, p.Y)); name = e.Current.Name ?? ""; Names.TryGetValue(e.Current.ControlType, out type); } catch { }
    found["name"] = Cut(name.Trim(), 300); found["type"] = type ?? "";
    return found;
  }

  static void Ours(POINT p, bool any) {                            // is it really the window that was seen? Nothing else may get the click
    IntPtr top = GetAncestor(WindowFromPoint(p), 2); int pid = Owner(top);
    if (Own(top)) throw new Problem("The window of Curlicue is in the way there. It cannot click on that.");
    if (any || top == target || pid == Owner(target)) return;
    throw new Problem("Another window lies over that place. Bring the right window to the front, then look again.");
  }

  static Dictionary<string, object> Click(Dictionary<string, object> d) {
    Ready();
    var p = Place(d, "n", "x", "y");
    Ours(p, !d.ContainsKey("n"));
    Glide(p.X, p.Y);
    bool right = Yes(d, "right");
    for (int i = 0; i < (Yes(d, "double") ? 2 : 1); i++) { Send(Button(right ? 8u : 2u, 0)); Thread.Sleep(35); Send(Button(right ? 16u : 4u, 0)); Thread.Sleep(60); }
    return null;
  }

  static Dictionary<string, object> Drag(Dictionary<string, object> d) {
    Ready();
    POINT a = Place(d, "n", "x", "y"), b = Place(d, "to", "x2", "y2");
    Ours(a, !d.ContainsKey("n"));
    Glide(a.X, a.Y); Send(Button(2, 0)); Thread.Sleep(120);
    try { Glide(b.X, b.Y); Thread.Sleep(120); } finally { Send(Button(4, 0)); }
    return null;
  }

  static Dictionary<string, object> Scroll(Dictionary<string, object> d) {
    Ready();
    POINT p;
    if (d.ContainsKey("n") && d["n"] != null) p = Place(d, "n", "x", "y");
    else { RECT r; GetWindowRect(target == IntPtr.Zero ? GetForegroundWindow() : target, out r); p = new POINT { X = (r.L + r.R) / 2, Y = (r.T + r.B) / 2 }; }
    Ours(p, false);
    Glide(p.X, p.Y);
    int times = Math.Max(1, Math.Min(30, Number(d, "times", 5)));
    for (int i = 0; i < times; i++) { Send(Button(0x800, Yes(d, "up") ? 120 : -120)); Thread.Sleep(18); }
    return null;
  }

  // ---------------------------------------------------------------- the keyboard
  static INPUT Press(ushort vk, bool up) {
    bool far = vk >= 0x21 && vk <= 0x2E || vk == 0x5B;
    return new INPUT { type = 1, u = new BOTH { k = new KEY { vk = vk, flags = (up ? 2u : 0) | (far ? 1u : 0) } } };
  }
  static INPUT Letter(char c, bool up) { return new INPUT { type = 1, u = new BOTH { k = new KEY { scan = c, flags = 4u | (up ? 2u : 0) } } }; }

  static void All() {                                              // MEASURED: fields of older programs do not know Ctrl+A, so "instead of what is there" came behind it
    try {
      var w = new IntPtr(AutomationElement.FocusedElement.Current.NativeWindowHandle); IntPtr done;
      if (w != IntPtr.Zero && Class(w).IndexOf("edit", StringComparison.OrdinalIgnoreCase) >= 0 && SendMessageTimeout(w, 0xB1, IntPtr.Zero, new IntPtr(-1), 2, 500, out done) != IntPtr.Zero) return;
    } catch { }
    Send(Press(0x11, false), Press(0x41, false), Press(0x41, true), Press(0x11, true));
  }

  static Dictionary<string, object> Type(Dictionary<string, object> d) {
    Ready();
    if (d.ContainsKey("n") && d["n"] != null) {
      var e = Thing(Number(d, "n", 0));
      if (e.Current.IsPassword) throw new Problem("That is a field for a password. Only the user types there.");
      if (!e.Current.HasKeyboardFocus) { var p = Place(d, "n", "x", "y"); Ours(p, false); Glide(p.X, p.Y); Send(Button(2, 0)); Thread.Sleep(30); Send(Button(4, 0)); Thread.Sleep(150); }
    }
    var now = AutomationElement.FocusedElement;
    if (now != null) {
      if (now.Current.IsPassword) throw new Problem("That is a field for a password. Only the user types there.");
    }
    if (Yes(d, "over")) { All(); Thread.Sleep(40); }
    IntPtr front = GetForegroundWindow();
    int k = 0;
    foreach (char c in Text(d, "text").Replace("\r\n", "\n")) {
      if (++k % 12 == 0) { if (GetForegroundWindow() != front) throw new Problem("Another window came to the front while it typed, so it stopped. A part of the text is there."); if (Moved()) throw new Problem("USER"); }
      if (c == '\n') { if (Yes(d, "soft")) Send(Press(0x10, false), Press(0x0D, false), Press(0x0D, true), Press(0x10, true)); else Send(Press(0x0D, false), Press(0x0D, true)); }
      else if (c == '\t') Send(Press(0x09, false), Press(0x09, true));
      else Send(Letter(c, false), Letter(c, true));
      Thread.Sleep(4);
    }
    if (Yes(d, "enter")) { Thread.Sleep(60); Send(Press(0x0D, false), Press(0x0D, true)); }
    return null;
  }

  static readonly Dictionary<string, ushort> Called = new Dictionary<string, ushort> { { "ctrl", 0x11 }, { "control", 0x11 }, { "shift", 0x10 }, { "alt", 0x12 }, { "win", 0x5B }, { "enter", 0x0D }, { "return", 0x0D }, { "esc", 0x1B }, { "escape", 0x1B }, { "tab", 0x09 }, { "space", 0x20 }, { "backspace", 0x08 }, { "delete", 0x2E }, { "del", 0x2E },
    { "up", 0x26 }, { "down", 0x28 }, { "left", 0x25 }, { "right", 0x27 }, { "home", 0x24 }, { "end", 0x23 }, { "pageup", 0x21 }, { "pagedown", 0x22 }, { "insert", 0x2D }, { "plus", 0xBB }, { "minus", 0xBD }, { "playpause", 0xB3 }, { "nexttrack", 0xB0 }, { "previoustrack", 0xB1 }, { "volumeup", 0xAF }, { "volumedown", 0xAE }, { "mute", 0xAD } };

  static readonly System.Text.RegularExpressions.Regex Everything = new System.Text.RegularExpressions.Regex(@"^\s*(ctrl|control|strg)\s*\+\s*a\s*$", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
  static Dictionary<string, object> Keys(string combo) {
    Ready();
    if (Everything.IsMatch(combo)) { All(); return null; }
    var all = new List<ushort>();
    foreach (string part in combo.ToLower().Replace(" ", "").Split('+')) {
      ushort vk; int f;
      if (Called.TryGetValue(part, out vk)) all.Add(vk);
      else if (part.Length > 1 && part[0] == 'f' && int.TryParse(part.Substring(1), out f) && f >= 1 && f <= 12) all.Add((ushort)(0x6F + f));
      else if (part.Length == 1) all.Add((ushort)(VkKeyScan(part[0]) & 0xFF));
      else throw new Problem("There is no key “" + part + "”. Say it like ctrl+s, alt+tab, enter or f5.");
    }
    var inputs = all.Select(v => Press(v, false)).Concat(all.AsEnumerable().Reverse().Select(v => Press(v, true))).ToArray();
    Send(inputs);
    return null;
  }

  // ---------------------------------------------------------------- a picture of the screen
  // The window in front as 48 x 27 grey values, to tell whether a click changed anything that no list shows, such as a picture or a slider of its own making
  static Dictionary<string, object> Grid() {
    RECT r; var none = new Dictionary<string, object> { { "grid", "" } };
    if (target == IntPtr.Zero || !GetWindowRect(target, out r) || r.R - r.L < 48 || r.B - r.T < 27) return none;
    using (var whole = new Bitmap(r.R - r.L, r.B - r.T)) using (var small = new Bitmap(48, 27)) {
      using (var g = Graphics.FromImage(whole)) g.CopyFromScreen(new Point(r.L, r.T), Point.Empty, whole.Size);
      using (var g = Graphics.FromImage(small)) { g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBilinear; g.DrawImage(whole, 0, 0, 48, 27); }
      var values = new StringBuilder();
      for (int y = 0; y < 27; y++) for (int x = 0; x < 48; x++) { var c = small.GetPixel(x, y); values.Append(((c.R * 3 + c.G * 6 + c.B) / 10).ToString("x2")); }
      return new Dictionary<string, object> { { "grid", values.ToString() } };
    }
  }

  static Dictionary<string, object> Shot(int wide) {
    var s = Screen.PrimaryScreen.Bounds;
    using (var whole = new Bitmap(s.Width, s.Height)) {
      using (var g = Graphics.FromImage(whole)) g.CopyFromScreen(s.Location, Point.Empty, s.Size);
      int w = Math.Min(wide, s.Width), h = s.Height * w / s.Width, light = 0;
      using (var small = new Bitmap(w, h)) {
        using (var g = Graphics.FromImage(small)) { g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic; g.DrawImage(whole, 0, 0, w, h); }
        for (int x = 5; x < w; x += 40) for (int y = 5; y < h; y += 40) { var c = small.GetPixel(x, y); if (c.R + c.G + c.B > 12) light++; }
        if (light == 0) throw new Problem("The screen is black: it is off, or this computer is locked.");
        using (var box = new MemoryStream()) {
          var how = new EncoderParameters(1); how.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, 82L);
          small.Save(box, ImageCodecInfo.GetImageEncoders().First(e => e.MimeType == "image/jpeg"), how);
          return new Dictionary<string, object> { { "picture", "data:image/jpeg;base64," + Convert.ToBase64String(box.ToArray()) } };
        }
      }
    }
  }

  // ---------------------------------------------------------------- what the user sees while it works: a frame, a line of words and a way to stop it
  static void Show(string text, bool on, bool ask) {
    if (pill == null) {
      if (!on) return;
      var ready = new ManualResetEvent(false);
      var thread = new Thread(() => { SetThreadDpiAwarenessContext(new IntPtr(-4)); pill = new Pill(() => Tell(new { stop = true }), yes => Tell(new { yes })); var made = pill.Handle; ready.Set(); Application.Run(); });
      thread.SetApartmentState(ApartmentState.STA); thread.IsBackground = true; thread.Start(); ready.WaitOne(5000);
    }
    pill.Say(text, on, ask);
  }

  class Quiet : Form {                                            // never takes the keyboard, and is not in pictures of the screen
    protected override bool ShowWithoutActivation { get { return true; } }
    protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= 0x08000000 | 0x80 | 0x8; return p; } }
    protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); SetWindowDisplayAffinity(Handle, 0x11); }
  }

  class Frame : Quiet {
    public Frame() { FormBorderStyle = FormBorderStyle.None; StartPosition = FormStartPosition.Manual; Bounds = Screen.PrimaryScreen.Bounds; BackColor = TransparencyKey = Color.FromArgb(1, 2, 3); ShowInTaskbar = false; }
    protected override CreateParams CreateParams { get { var p = base.CreateParams; p.ExStyle |= 0x20 | 0x80000; return p; } }
    protected override void OnPaint(PaintEventArgs e) { using (var pen = new Pen(Color.FromArgb(216, 196, 156), 8)) e.Graphics.DrawRectangle(pen, 0, 0, Width, Height); }
  }

  class Pill : Quiet {
    readonly Label words = new Label(); readonly Button stop, allow, no; readonly Frame frame = new Frame(); readonly float scale;
    Button Make(string text, int from, int wide, bool main, Action pressed) {
      var b = new Button { Text = text, FlatStyle = FlatStyle.Flat, BackColor = main ? Color.FromArgb(216, 196, 156) : Color.FromArgb(70, 63, 56), ForeColor = main ? Color.FromArgb(38, 34, 30) : Color.White, Font = new Font("Segoe UI", 14 * scale, FontStyle.Bold, GraphicsUnit.Pixel) };
      b.FlatAppearance.BorderSize = 0;
      b.Bounds = new Rectangle(Width - (int)(from * scale), (int)(7 * scale), (int)(wide * scale), Height - (int)(14 * scale)); b.Click += (x, y) => pressed();
      Controls.Add(b);
      return b;
    }
    public Pill(Action stopped, Action<bool> answered) {
      using (var g = CreateGraphics()) scale = g.DpiX / 96f;
      FormBorderStyle = FormBorderStyle.None; StartPosition = FormStartPosition.Manual; BackColor = Color.FromArgb(38, 34, 30); ShowInTaskbar = false; AutoScaleMode = AutoScaleMode.None;
      Size = new Size((int)(520 * scale), (int)(44 * scale));
      var s = Screen.PrimaryScreen.Bounds; Location = new Point(s.X + (s.Width - Width) / 2, s.Y + (int)(10 * scale));
      words.ForeColor = Color.FromArgb(244, 238, 228); words.Font = new Font("Segoe UI", 15 * scale, GraphicsUnit.Pixel); words.TextAlign = ContentAlignment.MiddleLeft; words.AutoEllipsis = true;
      stop = Make("Stop", 84, 70, true, stopped); no = Make("No", 84, 70, false, () => answered(false)); allow = Make("Allow", 164, 74, true, () => answered(true));
      no.Visible = allow.Visible = false;
      Controls.Add(words);
      var round = new System.Drawing.Drawing2D.GraphicsPath(); int q = Height; round.AddArc(0, 0, q, q, 90, 180); round.AddArc(Width - q, 0, q, q, 270, 180); round.CloseFigure(); Region = new Region(round);
      var made = frame.Handle;
    }
    public void Say(string text, bool on, bool ask) { BeginInvoke((Action)(() => { words.Text = text; stop.Visible = !ask; no.Visible = allow.Visible = ask; words.Bounds = new Rectangle((int)(18 * scale), 0, Width - (int)((ask ? 190 : 108) * scale), Height); if (on != Visible) { Visible = on; frame.Visible = on; } })); }
    public void End() { try { BeginInvoke((Action)(() => { frame.Close(); Close(); Application.ExitThread(); })); } catch { } }
  }
}

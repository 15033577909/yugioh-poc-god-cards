using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Media;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace SliferSummonOverlay
{
    static class Native
    {
        public const int PROCESS_VM_READ = 0x0010;

        public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

        [DllImport("user32.dll")]
        public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);

        [DllImport("user32.dll")]
        public static extern bool IsWindowVisible(IntPtr hWnd);

        [DllImport("user32.dll")]
        public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);

        [DllImport("user32.dll")]
        public static extern bool GetClientRect(IntPtr hWnd, out RECT lpRect);

        [DllImport("user32.dll")]
        public static extern bool ClientToScreen(IntPtr hWnd, ref POINT lpPoint);

        [DllImport("user32.dll")]
        public static extern bool SetProcessDPIAware();

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern IntPtr OpenProcess(int dwDesiredAccess, bool bInheritHandle, int dwProcessId);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool ReadProcessMemory(IntPtr hProcess, IntPtr lpBaseAddress,
            out ushort lpBuffer, int dwSize, out IntPtr lpNumberOfBytesRead);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool CloseHandle(IntPtr hObject);

        [StructLayout(LayoutKind.Sequential)]
        public struct RECT { public int Left, Top, Right, Bottom; }

        [StructLayout(LayoutKind.Sequential)]
        public struct POINT { public int X, Y; }
    }

    class AnimData
    {
        public string Name;
        public byte[] Gif;
        public byte[] Wav;
        public int DurationMs;
    }

    static class Animations
    {
        public static AnimData SkyDragon;
        public static AnimData Obelisk;
        public static AnimData Ra;

        static byte[] ReadRes(string name, bool required)
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream s = asm.GetManifestResourceStream(name))
            {
                if (s == null)
                {
                    if (required) throw new Exception("missing resource " + name);
                    return null;
                }
                using (MemoryStream ms = new MemoryStream())
                {
                    s.CopyTo(ms);
                    return ms.ToArray();
                }
            }
        }

        public static void Load()
        {
            if (SkyDragon != null) return;
            AnimData sky = new AnimData();
            sky.Name = "天空龙";
            sky.Gif = ReadRes("SliferSummon.gif", true);
            sky.Wav = ReadRes("SliferSummon.wav", false);
            sky.DurationMs = 1000;
            SkyDragon = sky;

            AnimData ob = new AnimData();
            ob.Name = "巨神兵";
            ob.Gif = ReadRes("ObeliskSummon.gif", true);
            ob.Wav = ReadRes("ObeliskSummon.wav", false);
            ob.DurationMs = 1000;
            Obelisk = ob;

            AnimData ra = new AnimData();
            ra.Name = "翼神龙";
            ra.Gif = ReadRes("RaSummon.gif", true);
            ra.Wav = ReadRes("RaSummon.wav", false);
            ra.DurationMs = 1000;
            Ra = ra;
        }
    }

    class OverlayForm : Form
    {
        PictureBox pic;
        System.Windows.Forms.Timer closeTimer;
        SoundPlayer player;
        MemoryStream imgStream;
        MemoryStream wavStream;
        int durationMs;

        public OverlayForm(Rectangle bounds, AnimData anim)
        {
            Animations.Load();
            durationMs = anim.DurationMs;
            AutoScaleMode = AutoScaleMode.None;
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual;
            Bounds = bounds;
            BackColor = Color.Black;
            TopMost = true;
            ShowInTaskbar = false;
            KeyPreview = false;

            imgStream = new MemoryStream(anim.Gif);
            Image img = Image.FromStream(imgStream);
            pic = new PictureBox();
            pic.BackColor = Color.Black;
            pic.SizeMode = PictureBoxSizeMode.StretchImage;
            pic.Image = img;

            int vw = bounds.Width;
            int vh = bounds.Height * 9 / 16;
            if (vh > bounds.Height)
            {
                vh = bounds.Height;
                vw = bounds.Height * 16 / 9;
            }
            pic.Bounds = new Rectangle((bounds.Width - vw) / 2, (bounds.Height - vh) / 2, vw, vh);
            Controls.Add(pic);

            if (anim.Wav != null)
            {
                try
                {
                    wavStream = new MemoryStream(anim.Wav);
                    player = new SoundPlayer(wavStream);
                    player.Play();
                }
                catch { }
            }

            closeTimer = new System.Windows.Forms.Timer();
            closeTimer.Interval = durationMs;
            closeTimer.Tick += delegate(object sender, EventArgs e)
            {
                closeTimer.Stop();
                Close();
            };
            Shown += delegate(object sender, EventArgs e) { closeTimer.Start(); };
        }

        protected override bool ShowWithoutActivation
        {
            get { return true; }
        }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= 0x08000000; // WS_EX_NOACTIVATE
                cp.ExStyle |= 0x00000080; // WS_EX_TOOLWINDOW
                return cp;
            }
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            try { closeTimer.Stop(); closeTimer.Dispose(); } catch { }
            try { if (player != null) { player.Stop(); player.Dispose(); } } catch { }
            try { if (pic != null) { pic.Image = null; pic.Dispose(); } } catch { }
            try { if (imgStream != null) imgStream.Dispose(); } catch { }
            try { if (wavStream != null) wavStream.Dispose(); } catch { }
            base.OnFormClosed(e);
        }
    }

    class MonitorContext : ApplicationContext
    {
        const uint CPU_FIELD = 0xA55D74;
        const uint P1_FIELD = 0xA56AB8;
        const int ZONE_STRIDE = 0x90;
        const int ZONE_COUNT = 5;
        const int SKY_DRAGON_SLOT = 0x3B7;
        const int OBELISK_SLOT = 0x454;
        const int RA_SLOT = 0x456;

        class GameWin
        {
            public int Pid;
            public IntPtr Hwnd;
        }

        class ProcState
        {
            public IntPtr Handle;
            public bool SkyPresent;
            public bool ObeliskPresent;
            public bool RaPresent;
        }

        class PendingAnim
        {
            public AnimData Anim;
            public Rectangle Bounds;
            public int Pid;
        }

        System.Windows.Forms.Timer timer;
        Dictionary<int, ProcState> procs = new Dictionary<int, ProcState>();
        List<OverlayForm> forms = new List<OverlayForm>();
        Queue<PendingAnim> pending = new Queue<PendingAnim>();
        DateTime started = DateTime.Now;
        DateTime lastSeen = DateTime.MinValue;
        bool everSeen = false;

        public MonitorContext()
        {
            timer = new System.Windows.Forms.Timer();
            timer.Interval = 25;
            timer.Tick += Tick;
            timer.Start();
        }

        static void Log(string s)
        {
            try
            {
                File.AppendAllText(Path.Combine(Path.GetTempPath(), "slifer_overlay.log"),
                    DateTime.Now.ToString("HH:mm:ss.fff") + " " + s + Environment.NewLine);
            }
            catch { }
        }

        List<GameWin> FindGames()
        {
            List<GameWin> list = new List<GameWin>();
            Native.EnumWindows(delegate(IntPtr hWnd, IntPtr lParam)
            {
                if (!Native.IsWindowVisible(hWnd)) return true;
                StringBuilder sb = new StringBuilder(256);
                Native.GetWindowText(hWnd, sb, sb.Capacity);
                string title = sb.ToString();
                if (title.Length == 0) return true;
                if (title.IndexOf("游戏王混沌力量") < 0 && title.IndexOf("游戏王") < 0) return true;
                uint pid;
                Native.GetWindowThreadProcessId(hWnd, out pid);
                if (pid == 0) return true;
                try
                {
                    Process p = Process.GetProcessById((int)pid);
                    string pn = p.ProcessName.ToLowerInvariant();
                    if (pn.Contains("chrome") || pn.Contains("msedge") || pn.Contains("firefox") ||
                        pn.Contains("code") || pn.Contains("explorer") || pn.Contains("doubao"))
                        return true;
                }
                catch { return true; }
                GameWin g = new GameWin();
                g.Pid = (int)pid;
                g.Hwnd = hWnd;
                list.Add(g);
                return true;
            }, IntPtr.Zero);
            return list;
        }

        int ReadSummonMask(IntPtr hProc)
        {
            int mask = 0;
            if (hProc == IntPtr.Zero) return 0;
            for (int owner = 0; owner < 2; owner++)
            {
                uint baseAddr = owner == 0 ? CPU_FIELD : P1_FIELD;
                for (int z = 0; z < ZONE_COUNT; z++)
                {
                    ushort v;
                    IntPtr read;
                    IntPtr addr = (IntPtr)(baseAddr + (uint)(z * ZONE_STRIDE));
                    if (!Native.ReadProcessMemory(hProc, addr, out v, 2, out read)) continue;
                    int slot = v & 0xfff;
                    if (slot == SKY_DRAGON_SLOT) mask |= 1;
                    if (slot == OBELISK_SLOT) mask |= 2;
                    if (slot == RA_SLOT) mask |= 4;
                }
            }
            return mask;
        }

        Rectangle GetClientScreenRect(IntPtr hwnd)
        {
            Native.RECT rc;
            Native.GetClientRect(hwnd, out rc);
            Native.POINT pt = new Native.POINT();
            pt.X = 0; pt.Y = 0;
            Native.ClientToScreen(hwnd, ref pt);
            int w = Math.Max(1, rc.Right - rc.Left);
            int h = Math.Max(1, rc.Bottom - rc.Top);
            return new Rectangle(pt.X, pt.Y, w, h);
        }

        void Trigger(AnimData anim, IntPtr hwnd, int pid)
        {
            Rectangle bounds = GetClientScreenRect(hwnd);
            if (bounds.Width < 100 || bounds.Height < 100) bounds = new Rectangle(0, 0, 800, 600);
            PendingAnim pa = new PendingAnim();
            pa.Anim = anim;
            pa.Bounds = bounds;
            pa.Pid = pid;
            pending.Enqueue(pa);
        }

        void PumpPending()
        {
            if (forms.Count > 0 || pending.Count == 0) return;
            PendingAnim pa = pending.Dequeue();
            Animations.Load();
            if (pa.Anim == null) return;
            OverlayForm f = new OverlayForm(pa.Bounds, pa.Anim);
            forms.Add(f);
            f.FormClosed += delegate(object sender, FormClosedEventArgs e)
            {
                forms.Remove((OverlayForm)sender);
            };
            Log("SHOW " + pa.Anim.Name + " pid=" + pa.Pid + " bounds=" + pa.Bounds.X + "," + pa.Bounds.Y + "," +
                pa.Bounds.Width + "," + pa.Bounds.Height + " dur=" + pa.Anim.DurationMs);
            f.Show();
        }

        void Tick(object sender, EventArgs e)
        {
            DateTime now = DateTime.Now;
            List<GameWin> wins = FindGames();
            if (wins.Count > 0)
            {
                everSeen = true;
                lastSeen = now;
            }
            else if ((everSeen && (now - lastSeen).TotalSeconds > 5) ||
                     (!everSeen && (now - started).TotalSeconds > 20))
            {
                timer.Stop();
                ExitThread();
                return;
            }

            HashSet<int> alive = new HashSet<int>();
            foreach (GameWin w in wins)
            {
                alive.Add(w.Pid);
                ProcState ps;
                if (!procs.TryGetValue(w.Pid, out ps))
                {
                    ps = new ProcState();
                    ps.Handle = Native.OpenProcess(Native.PROCESS_VM_READ, false, w.Pid);
                    ps.SkyPresent = false;
                    ps.ObeliskPresent = false;
                    ps.RaPresent = false;
                    procs[w.Pid] = ps;
                }
                int mask = ReadSummonMask(ps.Handle);
                bool sky = (mask & 1) != 0;
                bool ob = (mask & 2) != 0;
                bool ra = (mask & 4) != 0;
                Animations.Load();
                if (sky && !ps.SkyPresent) Trigger(Animations.SkyDragon, w.Hwnd, w.Pid);
                if (ob && !ps.ObeliskPresent) Trigger(Animations.Obelisk, w.Hwnd, w.Pid);
                if (ra && !ps.RaPresent) Trigger(Animations.Ra, w.Hwnd, w.Pid);
                ps.SkyPresent = sky;
                ps.ObeliskPresent = ob;
                ps.RaPresent = ra;
            }
            List<int> dead = new List<int>();
            foreach (int pid in procs.Keys)
            {
                if (!alive.Contains(pid)) dead.Add(pid);
            }
            foreach (int pid in dead)
            {
                ProcState ps = procs[pid];
                try { if (ps.Handle != IntPtr.Zero) Native.CloseHandle(ps.Handle); } catch { }
                procs.Remove(pid);
            }
            PumpPending();
        }
    }

    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            try { Native.SetProcessDPIAware(); } catch { }
            bool preview = args.Length > 0 && args[0] == "--preview";
            int previewAnim = 0;
            if (preview && args.Length > 1)
            {
                string a = args[1].ToLowerInvariant();
                if (a.IndexOf("obelisk") >= 0) previewAnim = 1;
                else if (a.IndexOf("ra") >= 0 || a.IndexOf("翼") >= 0) previewAnim = 2;
            }
            Mutex mutex = null;
            bool created = true;
            if (!preview)
            {
                mutex = new Mutex(true, "SliferSummonOverlaySingleInstance", out created);
                if (!created) return 0;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            if (preview)
            {
                Animations.Load();
                AnimData anim = previewAnim == 0 ? Animations.SkyDragon :
                    (previewAnim == 1 ? Animations.Obelisk : Animations.Ra);
                OverlayForm f = new OverlayForm(new Rectangle(100, 100, 800, 600), anim);
                Application.Run(f);
                return 0;
            }
            Application.Run(new MonitorContext());
            if (mutex != null)
            {
                try { mutex.ReleaseMutex(); } catch { }
            }
            return 0;
        }
    }
}
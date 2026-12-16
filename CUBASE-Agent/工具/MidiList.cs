using System;
using System.Runtime.InteropServices;

public class MidiList
{
    [DllImport("winmm.dll")]
    public static extern int midiInGetNumDevs();

    [DllImport("winmm.dll")]
    public static extern int midiOutGetNumDevs();

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Ansi)]
    public struct CAPS
    {
        public short wMid;
        public short wPid;
        public int vDriverVersion;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)]
        public string szPname;
        public int dwSupport;
    }

    [DllImport("winmm.dll", CharSet = CharSet.Ansi)]
    public static extern int midiInGetDevCaps(IntPtr id, ref CAPS caps, int size);

    [DllImport("winmm.dll", CharSet = CharSet.Ansi)]
    public static extern int midiOutGetDevCaps(IntPtr id, ref CAPS caps, int size);
}

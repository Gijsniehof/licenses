// Tries the real license check on a Windows PC, without your own program.
using System;
using System.Runtime.InteropServices;
using System.Runtime.Versioning;
using Licensing;

// Makes .NET Framework use the system's modern TLS settings, which GitHub needs.
[assembly: TargetFramework(".NETFramework,Version=v4.7.2")]

internal static class LicenseTest
{
    private static void Main()
    {
        try
        {
            LicenseGate.Require();
            MessageBox(IntPtr.Zero, "It works! This PC is licensed.", "License test", 0x40);
        }
        catch (Exception e)
        {
            MessageBox(IntPtr.Zero, "Something went wrong. Send this to Claude:\n\n" + e,
                       "License test", 0x10);
        }
    }

    [DllImport("user32.dll", CharSet = CharSet.Unicode, EntryPoint = "MessageBoxW")]
    private static extern int MessageBox(IntPtr owner, string text, string caption, uint type);
}

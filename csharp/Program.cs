// Example console app with the license check in front.
using System;
using Licensing;

internal static class Program
{
    private static void Main()
    {
        LicenseGate.Require();
        Console.WriteLine("Licensed! Your app starts here.");
    }
}

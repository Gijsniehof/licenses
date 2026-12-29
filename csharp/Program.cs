// Example console app with the license check in front.
using System;
using System.Threading.Tasks;
using Licensing;

internal static class Program
{
    private const string BaseUrl = "https://gijsniehof.github.io/licenses";
    private const string PublicKey = "PASTE_YOUR_PUBLIC_KEY_HERE";  // from: python license.py init
    private const string Product = "my-app";  // don't change this later: it changes every HWID

    private static async Task<int> Main()
    {
        var client = new LicenseClient(BaseUrl, PublicKey, Product);
        try
        {
            await client.CheckAsync();
        }
        catch (LicenseException e)
        {
            Console.WriteLine(e.Message);
            Console.WriteLine("Your HWID: " + client.Hwid);
            Console.WriteLine("Press Enter to close.");
            Console.ReadLine();
            return 1;
        }

        Console.WriteLine("Licensed! Your app starts here.");
        return 0;
    }
}

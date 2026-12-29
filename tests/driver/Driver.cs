// Lets the Python tests drive the C# client. Arguments: url publicKey cachePath hwid daysAhead offlineDays
using System;
using System.Threading.Tasks;
using Licensing;

internal static class Driver
{
    private static async Task Main(string[] a)
    {
        var client = new LicenseClient(a[0], a[1], "app", int.Parse(a[5]), a[2], a[3]);
        long shift = long.Parse(a[4]) * 86400;
        client.Now = () => DateTimeOffset.UtcNow.ToUnixTimeSeconds() + shift;
        try
        {
            DateTimeOffset? expires = await client.CheckAsync();
            Console.WriteLine(expires.HasValue ? "ok until" : "ok");
        }
        catch (LicenseException e) { Console.WriteLine(e.Problem); }
    }
}

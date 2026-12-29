# Licenses

HWID licensing for a C# app, without a server. GitHub Pages hosts one signed license file per
PC. The app downloads the file for its own HWID and checks the signature.

**This repository is public.** The signing key and customer names stay on your own PC, in the
`.hwid-licenses` folder in your user folder.

## Set up (once)

Needs Python 3.10 or newer and [Git](https://git-scm.com).

```sh
git clone https://github.com/Gijsniehof/licenses
cd licenses
pip install -r requirements.txt
python license.py init
```

`init` creates your signing key and prints your public key. Back up the `.hwid-licenses`
folder somewhere private. If you lose the key, you need to put a new public key in your app and
license everyone again. If it leaks, others can make licenses.

## Add it to your app

Add `csharp/LicenseClient.cs` to your project and run this at startup:

```csharp
using Licensing;

var client = new LicenseClient("https://gijsniehof.github.io/licenses", "YOUR_PUBLIC_KEY", "my-app");
try
{
    await client.CheckAsync();
}
catch (LicenseException e)
{
    Console.WriteLine(e.Message);
    Console.WriteLine("Your HWID: " + client.Hwid);
    return;
}
```

That is for a console app. `csharp/Program.cs` is a full example.

**WinForms:** in `Program.cs`, just before `Application.Run(...)`:

```csharp
var client = new LicenseClient("https://gijsniehof.github.io/licenses", "YOUR_PUBLIC_KEY", "my-app");
try
{
    client.CheckAsync().GetAwaiter().GetResult();
}
catch (LicenseException e)
{
    Clipboard.SetText(client.Hwid);
    MessageBox.Show(e.Message + "\n\nYour HWID (copied to the clipboard):\n" + client.Hwid);
    return;
}
```

**WPF:** in `App.xaml.cs`, inside the `App` class:

```csharp
protected override void OnStartup(StartupEventArgs args)
{
    var client = new LicenseClient("https://gijsniehof.github.io/licenses", "YOUR_PUBLIC_KEY", "my-app");
    try
    {
        client.CheckAsync().GetAwaiter().GetResult();
    }
    catch (LicenseException e)
    {
        Clipboard.SetText(client.Hwid);
        MessageBox.Show(e.Message + "\n\nYour HWID (copied to the clipboard):\n" + client.Hwid);
        Environment.Exit(1);
    }
    base.OnStartup(args);
}
```

Pick a product name and keep it, because changing it
changes every HWID. Don't publish with trimming or Native AOT.

The app works for 7 days without internet. Pass `offlineDays: 0` to always require it.

## Manage licenses

```sh
python license.py add HWID --name "Jan"              # never expires
python license.py add HWID --name "Jan" --days 30    # run again to renew
python license.py list
python license.py remove "Jan"                       # or the start of the HWID
```

Changes go online by themselves and can take about 10 minutes to reach apps.

## Limits to know about

- Someone who edits the app can remove the check. C# is easy to decompile.
- The offline limit is kept in a file on the user's PC, so a skilled user can stretch it by
  blocking GitHub and editing that file. An expiry date is signed and can't be edited, so use
  `--days` if this matters.
- Old licenses stay visible in the repository's history. They contain only a hashed HWID and dates.
- Reinstalling Windows changes the HWID, so that user needs a new license.

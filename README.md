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

1. Add `csharp/LicenseClient.cs` and `csharp/LicenseGate.cs` to your project. The public key is
   already filled in. On .NET Framework (4.7.2 or newer), also add references to
   `System.Net.Http` and `System.Runtime.Serialization`.
2. Add this line where your program starts:

```csharp
Licensing.LicenseGate.Require();
```

| App type | Where it goes |
|---|---|
| WinForms | `Program.cs`, just before `Application.Run(...)` |
| WPF | `App.xaml.cs`, first line of `OnStartup` (see below) |
| Console | First line of `Main`, or the top of `Program.cs` after the `using` lines |

For WPF, add this inside the `App` class if there's no `OnStartup` yet:

```csharp
protected override void OnStartup(System.Windows.StartupEventArgs e)
{
    Licensing.LicenseGate.Require();
    base.OnStartup(e);
}
```

A PC without a license sees its HWID, a Retry button and a Cancel button that closes the app.
For your own license screen, use `LicenseClient` directly.

Keep the `Product` name in `LicenseGate.cs` as it is, because changing it changes every HWID.
Don't publish with trimming or Native AOT.

The app works for 7 days without internet. To always require it, pass `offlineDays: 0` to
`LicenseClient` in `LicenseGate.cs`.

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

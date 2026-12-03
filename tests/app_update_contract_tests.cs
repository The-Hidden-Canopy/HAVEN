using System;
using Thc.UpdateNotifications;

static class Program
{
    static void Check(bool value, string description) { if (!value) throw new Exception(description); }
    sealed class Host : IApprovedUpdateHost
    {
        public ApprovedUpdateSnapshot? Snapshot;
        public int Routes;
        public Action? BeforeRead;
        public ApprovedUpdateSnapshot? ReadVerifiedLocalSnapshot(string id) { BeforeRead?.Invoke(); return Snapshot; }
        public bool RequestApprovedManagerReview(ApprovedUpdateReview request) { Routes++; return true; }
    }
    static void Main()
    {
        var now = new DateTimeOffset(2026, 11, 26, 12, 0, 0, TimeSpan.Zero);
        var installed = new InstalledReleaseIdentity("haven", "preview", "windows-x64", AppVersionScheme.SemVer,
            "0.1.0-preview.20261030.1");
        var release = new VerifiedPublishedReleaseIdentity("haven","preview","windows-x64",AppVersionScheme.SemVer,
            "0.1.0","approved publisher",new string('a',64),new string('b',64),now.AddHours(-1),now.AddHours(1));
        var snapshot = new ApprovedUpdateSnapshot(installed,release);
        Check(AppUpdateStatus.CompareVersions(AppVersionScheme.SemVer,"0.1.0-preview.20261030.10","0.1.0-preview.20261030.2")>0,"numeric prerelease");
        Check(AppUpdateStatus.CompareVersions(AppVersionScheme.SemVer,"0.1.0","0.1.0-preview.20261030.1")>0,"stable precedence");
        Check(AppUpdateStatus.CompareVersions(AppVersionScheme.SemVer,"1.0.0+build.1","1.0.0+build.2")==0,"build ignored");
        Check(AppUpdateStatus.CompareVersions(AppVersionScheme.WindowsNumeric,"1.10","1.9")>0,"numeric precedence");
        Check(AppUpdateStatus.CompareVersions(AppVersionScheme.WindowsNumeric,"1.0.0","1.0.0.0")==0,"windows trailing components");
        foreach(var invalid in new[]{"1.0.0.0","1.0.0-preview.01","1.0.0+","1.0.0-","1.0.0-preview.","4294967296.0.1"})
            Check(AppUpdateStatus.CompareVersions(AppVersionScheme.SemVer,invalid,"1.0.0") is null,"invalid semver");
        Check(AppUpdateStatus.CompareVersions(AppVersionScheme.WindowsNumeric,installed.Version,"1.0.0") is null,"cross scheme unavailable");
        Check(AppUpdateStatus.Evaluate("haven","windows-x64",snapshot,now) is not null,"fresh approved product");
        foreach(var bad in new[]{
            snapshot with {Release=release with {ProductId="crew"}},
            snapshot with {Release=release with {Channel="stable"}},
            snapshot with {Installed=installed with {Channel="stable"}, Release=release with {Channel="stable"}},
            snapshot with {Installed=installed with {Channel="unknown"}, Release=release with {Channel="unknown"}},
            snapshot with {Release=release with {Platform="windows-arm64"}},
            snapshot with {Release=release with {VersionScheme=AppVersionScheme.WindowsNumeric}},
            snapshot with {Release=release with {VerifiedAt=now.AddHours(-25)}},
            snapshot with {Release=release with {VerifiedAt=now.AddSeconds(1)}},
            snapshot with {Release=release with {ExpiresAt=now}},
            snapshot with {Release=release with {ArtifactDigest="invalid"}},
            snapshot with {Release=release with {Version="0.1.0-preview.20261030.1+same"}},
            snapshot with {Installed=installed with {Version="1.0.0"}},
            snapshot with {Installed=installed with {Version="corrupt"}},
        }) Check(AppUpdateStatus.Evaluate("haven","windows-x64",bad,now) is null,"invalid evidence hidden");
        var controller = new AppUpdateController("haven","windows-x64");
        Check(controller.Read(now) is null,"default hidden");
        var host = new Host { Snapshot=snapshot };
        controller.Attach(host);
        var shown=controller.Read(now);
        Check(shown is not null&&host.Routes==0,"read does not route");
        Check(!controller.RequestReview(now.AddHours(2),shown)&&host.Routes==0,"stale click rejected");
        host.Snapshot=snapshot with {Release=release with {ArtifactDigest=new string('c',64)}};
        Check(!controller.RequestReview(now,shown)&&host.Routes==0,"changed artifact rejected");
        host.Snapshot=snapshot;
        Check(controller.RequestReview(now,shown)&&host.Routes==1,"explicit review only");
        controller.Attach(null);
        Check(controller.Read(now) is null&&!controller.RequestReview(now,shown),"detached provider hidden");
        controller.Attach(host);
        host.BeforeRead=()=>controller.Attach(null);
        Check(controller.Read(now) is null,"provider replacement during read hidden");
        Console.WriteLine("Shared update contract: typed version precedence, fresh exact identity, hidden unknown, explicit route passed.");
    }
}

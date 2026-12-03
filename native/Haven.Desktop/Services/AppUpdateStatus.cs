using System;
using System.Globalization;

namespace Thc.UpdateNotifications;

// These types are produced exclusively by a host-composed, trusted in-process
// release verifier. They are not a schema for accepting user-supplied JSON,
// an assertion of verification, a URL, or an executable command.
public enum AppVersionScheme { Unknown, WindowsNumeric, SemVer }
public sealed record InstalledReleaseIdentity(string ProductId, string Channel, string Platform, AppVersionScheme VersionScheme, string Version);
public sealed record VerifiedPublishedReleaseIdentity(string ProductId, string Channel, string Platform,
    AppVersionScheme VersionScheme, string Version, string PublisherIdentity, string CatalogDigest, string ArtifactDigest,
    DateTimeOffset VerifiedAt, DateTimeOffset ExpiresAt);
public sealed record ApprovedUpdateSnapshot(InstalledReleaseIdentity Installed, VerifiedPublishedReleaseIdentity Release);
public sealed record ApprovedUpdateReview(string ProductId, string Channel, string Platform,
    AppVersionScheme VersionScheme, string InstalledVersion, string ApprovedVersion, string CatalogDigest, string ArtifactDigest);

public interface IApprovedUpdateHost
{
    // Fast local-only read of previously verified provider state; null means
    // unavailable. The provider must not fetch network data on this call.
    ApprovedUpdateSnapshot? ReadVerifiedLocalSnapshot(string productId);
    // Explicit user-click route to the same approved THC manager review. The
    // host resolves the request against its trusted catalog; no install or
    // execution is authorized by this request, and no paths are carried.
    bool RequestApprovedManagerReview(ApprovedUpdateReview request);
}

public static class AppUpdateStatus
{
    public static uint[]? ParseNumericVersion(string? version)
    {
        if (string.IsNullOrEmpty(version) || version.Length > 43) return null;
        string[] fields = version.Split('.');
        if (fields.Length is < 1 or > 4) return null;
        var values = new uint[4];
        for (int i = 0; i < fields.Length; i++)
        {
            string field = fields[i];
            if (field.Length is < 1 or > 10 || (field.Length > 1 && field[0] == '0')) return null;
            foreach (char ch in field) if (ch is < '0' or > '9') return null;
            if (!uint.TryParse(field, NumberStyles.None, CultureInfo.InvariantCulture, out values[i])) return null;
        }
        return values;
    }

    private sealed record SemanticVersion(uint[] Core, string[] Prerelease);
    private static SemanticVersion? ParseSemanticVersion(string? version)
    {
        if (string.IsNullOrEmpty(version) || version.Length > 128) return null;
        var main = version.Split('+');
        if (main.Length > 2 || (main.Length == 2 && !Identifiers(main[1], false, out _))) return null;
        int dash = main[0].IndexOf('-');
        var core = dash < 0 ? main[0] : main[0][..dash];
        if (core.Split('.').Length != 3) return null;
        var values = ParseNumericVersion(core);
        if (values is null) return null;
        string[] prerelease = [];
        if (dash >= 0 && !Identifiers(main[0][(dash + 1)..], true, out prerelease)) return null;
        return new SemanticVersion(values, prerelease);
    }

    private static bool Identifiers(string input, bool prerelease, out string[] values)
    {
        values = input.Split('.');
        if (values.Length is < 1 or > 16) return false;
        foreach (string field in values)
        {
            if (field.Length is < 1 or > 32) return false;
            bool numeric = true;
            foreach (char ch in field)
            {
                if (!(ch is >= '0' and <= '9') && !(ch is >= 'a' and <= 'z') &&
                    !(ch is >= 'A' and <= 'Z') && ch != '-') return false;
                if (!(ch is >= '0' and <= '9')) numeric = false;
            }
            if (prerelease && numeric && field.Length > 1 && field[0] == '0') return false;
        }
        return true;
    }

    private static bool NumericIdentifier(string value)
    {
        foreach (char ch in value) if (!(ch is >= '0' and <= '9')) return false;
        return true;
    }

    private static int CompareCore(uint[] left, uint[] right)
    {
        for (int i = 0; i < left.Length; i++)
        {
            int order = left[i].CompareTo(right[i]);
            if (order != 0) return order;
        }
        return 0;
    }

    public static int? CompareVersions(AppVersionScheme scheme, string? left, string? right)
    {
        if (scheme == AppVersionScheme.WindowsNumeric)
        {
            var a = ParseNumericVersion(left); var b = ParseNumericVersion(right);
            return a is null || b is null ? null : CompareCore(a, b);
        }
        if (scheme != AppVersionScheme.SemVer) return null;
        var x = ParseSemanticVersion(left); var y = ParseSemanticVersion(right);
        if (x is null || y is null) return null;
        int core = CompareCore(x.Core, y.Core);
        if (core != 0) return core;
        if (x.Prerelease.Length == 0 || y.Prerelease.Length == 0)
            return x.Prerelease.Length == y.Prerelease.Length ? 0 : x.Prerelease.Length == 0 ? 1 : -1;
        for (int i = 0; i < Math.Min(x.Prerelease.Length, y.Prerelease.Length); i++)
        {
            string a = x.Prerelease[i], b = y.Prerelease[i];
            bool an = NumericIdentifier(a), bn = NumericIdentifier(b);
            int order = an != bn ? (an ? -1 : 1) :
                an && a.Length != b.Length ? a.Length.CompareTo(b.Length) : string.CompareOrdinal(a, b);
            if (order != 0) return order;
        }
        return x.Prerelease.Length.CompareTo(y.Prerelease.Length);
    }

    private static bool Digest(string? value)
    {
        if (value is null || value.Length != 64) return false;
        foreach (char ch in value) if (!(ch is >= '0' and <= '9') && !(ch is >= 'a' and <= 'f')) return false;
        return true;
    }
    private static bool IdentityField(string? value)
    {
        if (string.IsNullOrEmpty(value) || value.Length > 96) return false;
        foreach (char ch in value) if (ch < ' ' || ch == '\u007f') return false;
        return true;
    }

    public static ApprovedUpdateReview? Evaluate(string productId, string platform,
        ApprovedUpdateSnapshot? snapshot, DateTimeOffset now)
    {
        if (snapshot is null || snapshot.Installed is null || snapshot.Release is null) return null;
        var installed = snapshot.Installed;
        var release = snapshot.Release;
        if (!string.Equals(installed.ProductId, productId, StringComparison.Ordinal) ||
            !string.Equals(release.ProductId, productId, StringComparison.Ordinal) ||
            !string.Equals(installed.Platform, platform, StringComparison.Ordinal) ||
            !string.Equals(release.Platform, platform, StringComparison.Ordinal) ||
            installed.VersionScheme == AppVersionScheme.Unknown || installed.VersionScheme != release.VersionScheme ||
            installed.Channel is not ("stable" or "preview" or "alpha" or "beta" or "early_access") ||
            !string.Equals(installed.Channel, release.Channel, StringComparison.Ordinal) ||
            !IdentityField(release.PublisherIdentity) || !Digest(release.CatalogDigest) || !Digest(release.ArtifactDigest))
            return null;
        if (release.VerifiedAt > now || now - release.VerifiedAt > TimeSpan.FromHours(24) ||
            release.ExpiresAt <= now || release.ExpiresAt <= release.VerifiedAt) return null;
        if (installed.Channel == "stable" && installed.VersionScheme == AppVersionScheme.SemVer &&
            (ParseSemanticVersion(installed.Version)?.Prerelease.Length > 0 ||
             ParseSemanticVersion(release.Version)?.Prerelease.Length > 0)) return null;
        int? order = CompareVersions(installed.VersionScheme, installed.Version, release.Version);
        if (order is null || order >= 0) return null;
        return new ApprovedUpdateReview(productId, installed.Channel, platform, installed.VersionScheme, installed.Version,
            release.Version, release.CatalogDigest, release.ArtifactDigest);
    }
}

// No default host is configured. Attaching a host is a local application
// composition decision, not an external input supplied to the UI.
public sealed class AppUpdateController(string productId, string platform)
{
    private IApprovedUpdateHost? _host;
    public void Attach(IApprovedUpdateHost? host) => _host = host;

    public ApprovedUpdateReview? Read(DateTimeOffset now)
    {
        var host = _host;
        if (host is null) return null;
        try
        {
            var snapshot = host.ReadVerifiedLocalSnapshot(productId);
            return ReferenceEquals(host, _host)
                ? AppUpdateStatus.Evaluate(productId, platform, snapshot, now)
                : null;
        }
        catch (Exception) { return null; }
    }

    public bool RequestReview(DateTimeOffset now, ApprovedUpdateReview? displayed)
    {
        // Recheck exact product/version/digest/age on click. A changed or stale
        // notice cannot be used to route a different release.
        var host = _host;
        var current = Read(now);
        if (host is null || current is null || displayed is null || current != displayed ||
            !ReferenceEquals(host, _host)) return false;
        try { return host.RequestApprovedManagerReview(current); }
        catch (Exception) { return false; }
    }
}

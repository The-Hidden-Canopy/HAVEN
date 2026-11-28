using Microsoft.UI.Xaml;
using Windows.Storage;
using Windows.Storage.Pickers;
using Windows.Storage.Streams;

namespace Haven.Desktop;

public sealed partial class MainWindow
{
    private const int MaxReviewedArtifactBytes = 384 * 1024;
    private const int MaxReviewedDocuments = 4;
    private static readonly HashSet<string> ReviewedArtifactIds = new(StringComparer.Ordinal)
    {
        "haven.bundle", "haven.buildthread", "haven.strata", "haven.creator",
        "haven.neural-foundry", "haven.neuroweave-inspector",
        "haven.ask-ida", "haven.crew-observer",
    };

    private static bool IsReviewedArtifactFeature(string? id) =>
        id is not null && ReviewedArtifactIds.Contains(id);

    private sealed record ArtifactSelection(object? Parameters, string? Message = null);

    private async Task<ArtifactSelection> PickReviewedArtifactAsync(string id)
    {
        if (!IsReviewedArtifactFeature(id))
            return new(null, "This is not an approved artifact inspector.");

        var multiple = id is "haven.neural-foundry" or "haven.neuroweave-inspector";
        var picker = new FileOpenPicker();
        picker.FileTypeFilter.Add(".json");
        if (id == "haven.creator")
        {
            picker.FileTypeFilter.Add(".carto");
            picker.FileTypeFilter.Add(".carto-prepared");
        }
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WinRT.Interop.WindowNative.GetWindowHandle(this));

        List<StorageFile> files;
        if (multiple)
        {
            files = (await picker.PickMultipleFilesAsync()).ToList();
        }
        else
        {
            var file = await picker.PickSingleFileAsync();
            files = file is null ? new() : new() { file };
        }
        if (files.Count == 0) return new(null, "No artifact selected.");
        if (files.Count > (multiple ? MaxReviewedDocuments : 1))
            return new(null, "Choose no more than four documents.");

        string? kind = null;
        if (id == "haven.strata")
        {
            kind = files[0].Name.ToLowerInvariant() switch
            {
                "manifest.json" => "strata-manifest",
                "scene.json" => "strata-scene",
                "citations.json" => "strata-citations",
                "provenance.json" => "strata-provenance",
                _ => null,
            };
            if (kind is null) return new(null, "Choose a STRATA manifest.json, scene.json, citations.json, or provenance.json.");
        }
        else if (id == "haven.creator")
        {
            var name = files[0].Name;
            kind = name.EndsWith(".carto-prepared", StringComparison.OrdinalIgnoreCase)
                ? "cartographer-prepared"
                : name.EndsWith(".carto", StringComparison.OrdinalIgnoreCase)
                    ? "cartographer-project"
                    : name.EndsWith(".vanta.json", StringComparison.OrdinalIgnoreCase)
                        ? "vanta-project" : null;
            if (kind is null) return new(null, "Choose a .carto, .carto-prepared or .vanta.json artifact.");
        }
        else if (files.Any(file => !file.Name.EndsWith(".json", StringComparison.OrdinalIgnoreCase)))
        {
            return new(null, "Choose JSON documents.");
        }

        // Read only handles returned by the user-visible picker. There is no
        // caller-supplied path, discovery scan, request to a network endpoint,
        // file name persistence, or unlimited read. Keep the entire encoded
        // payload below the existing 1 MiB named-pipe frame limit.
        var remaining = MaxReviewedArtifactBytes;
        var contents = new List<string>();
        foreach (var file in files)
        {
            using var stream = await file.OpenReadAsync();
            if (stream.Size == 0 || stream.Size > (ulong)remaining)
                return new(null, "Selected artifacts are empty or exceed the 384 KiB total limit.");
            using var reader = new DataReader(stream.GetInputStreamAt(0));
            var count = await reader.LoadAsync((uint)remaining + 1);
            if (count == 0 || count > (uint)remaining)
                return new(null, "Selected artifacts are empty or exceed the 384 KiB total limit.");
            var bytes = new byte[(int)count];
            reader.ReadBytes(bytes);
            remaining -= bytes.Length;
            contents.Add(Convert.ToBase64String(bytes));
        }
        if (multiple)
            return new(new { documents = contents.Select(content => new { content_b64 = content }).ToArray() });
        if (kind is not null)
            return new(new { kind, artifact_b64 = contents[0] });
        return new(new { artifact_b64 = contents[0] });
    }
}

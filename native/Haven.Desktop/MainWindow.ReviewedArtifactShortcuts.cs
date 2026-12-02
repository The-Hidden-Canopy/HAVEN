using System.Text.Json;
using Microsoft.UI.Xaml.Controls;

namespace Haven.Desktop;

public sealed partial class MainWindow
{
    private sealed class ArtifactShortcutPanel
    {
        public required StackPanel Panel { get; init; }
        public required TextBlock Output { get; init; }
        public int Generation { get; set; }
    }

    private readonly Dictionary<string, ArtifactShortcutPanel> _artifactShortcutPanels = new();

    private void EnsureReviewedArtifactShortcuts(string page)
    {
        var options = page switch
        {
            "tasks" => new[] { ("Crew", "haven.crew-observer"), ("BuildThread", "haven.buildthread"), ("BUNDLE", "haven.bundle") },
            "projects" => new[] { ("STRATA", "haven.strata"), ("Creator", "haven.creator") },
            "models" => new[] { ("Ask IDA", "haven.ask-ida"), ("Neural Foundry", "haven.neural-foundry"), ("NeuroWeave", "haven.neuroweave-inspector") },
            _ => Array.Empty<(string, string)>(),
        };
        if (options.Length == 0) return;

        if (!_artifactShortcutPanels.TryGetValue(page, out var shortcut))
        {
            var content = new StackPanel { Spacing = 8 };
            content.Children.Add(WorkflowText("Review a saved product record"));
            content.Children.Add(WorkflowText("Select a local artifact to inspect. The report is not live and does not change HAVEN records. Enable the inspector in Settings → Extensions first."));
            var actions = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 6 };
            var output = WorkflowText("");
            shortcut = new ArtifactShortcutPanel { Panel = content, Output = output };
            foreach (var (label, id) in options)
            {
                var featureId = id;
                var current = shortcut;
                actions.Children.Add(WorkflowButton($"Inspect {label}", async () =>
                {
                    var client = _client;
                    var generation = ++current.Generation;
                    current.Output.Text = "";
                    if (client is null)
                    {
                        current.Output.Text = "HAVEN Core is not connected.";
                        return;
                    }
                    var selected = await PickReviewedArtifactAsync(featureId);
                    if (generation != current.Generation || !ReferenceEquals(client, _client)) return;
                    if (selected.Parameters is null)
                    {
                        current.Output.Text = selected.Message ?? "No artifact selected.";
                        return;
                    }
                    var result = await client.LocalWorkflowAsync("features.action", new
                    {
                        action = "run", feature_id = featureId, command = "inspect", parameters = selected.Parameters,
                    });
                    if (generation != current.Generation || !ReferenceEquals(client, _client)) return;
                    WorkflowSuccess(result);
                    current.Output.Text = "Selected record; not a live connection or verified current state.\n" +
                        JsonSerializer.Serialize(result.GetProperty("result"), new JsonSerializerOptions { WriteIndented = true });
                }));
            }
            content.Children.Add(new ScrollViewer { Content = actions, HorizontalScrollBarVisibility = ScrollBarVisibility.Auto, HorizontalScrollMode = ScrollMode.Auto });
            content.Children.Add(output);
            var host = page switch { "tasks" => TasksPanel, "projects" => ProjectsPanel, _ => ModelsPanel };
            host.Children.Add(WrapCard(content));
            _artifactShortcutPanels.Add(page, shortcut);
        }
        // Reports are selected-file evidence for this visit, not retained
        // context that should follow a later navigation or identity change.
        shortcut.Generation++;
        shortcut.Output.Text = "";
    }
}

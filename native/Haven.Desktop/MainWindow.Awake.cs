using Microsoft.UI.Windowing;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media.Imaging;
using Windows.Graphics;

namespace Haven.Desktop;

public sealed partial class MainWindow
{
    private DispatcherTimer? _voiceTimer;
    private bool _voicePollInFlight;
    private bool _voiceIndicatorStopped;
    private long _voicePollStarted;
    private Window? _awakeWindow;
    private TextBlock? _awakeWindowText;

    private void StartAwakeIndicator()
    {
        _voiceTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        _voiceTimer.Tick += async (_, _) => await RefreshAwakeIndicatorAsync();
        _voiceTimer.Start();
    }

    private async Task RefreshAwakeIndicatorAsync()
    {
        if (_voiceIndicatorStopped || !IsOnline() || _client is null)
        {
            ShowAwakeIndicator(null);
            return;
        }
        if (_voicePollInFlight)
        {
            if (System.Diagnostics.Stopwatch.GetElapsedTime(_voicePollStarted) > TimeSpan.FromSeconds(2))
                ShowAwakeIndicator(null);
            return;
        }
        _voicePollInFlight = true;
        _voicePollStarted = System.Diagnostics.Stopwatch.GetTimestamp();
        var client = _client;
        try
        {
            var result = await client.GetVoiceStatusAsync();
            if (_voiceIndicatorStopped || !IsOnline() || !ReferenceEquals(client, _client)
                || System.Diagnostics.Stopwatch.GetElapsedTime(_voicePollStarted) > TimeSpan.FromSeconds(2))
            {
                ShowAwakeIndicator(null);
                return;
            }
            var enabled = result.TryGetProperty("enabled", out var value)
                && value.ValueKind == System.Text.Json.JsonValueKind.True;
            ShowAwakeIndicator(AwakeVoiceState.Label(enabled, GetString(result, "state")));
        }
        catch (Exception)
        {
            ShowAwakeIndicator(null);
        }
        finally
        {
            _voicePollInFlight = false;
        }
    }

    private void ShowAwakeIndicator(string? label)
    {
        if (_voiceIndicatorStopped) return;
        AwakeVoiceIndicator.Visibility = label is null ? Visibility.Collapsed : Visibility.Visible;
        AwakeVoiceText.Text = label ?? "";
        if (label is null)
        {
            _awakeWindow?.AppWindow.Hide();
            return;
        }
        if (_awakeWindow is null)
        {
            _awakeWindowText = new TextBlock { VerticalAlignment = VerticalAlignment.Center };
            var content = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
            content.Children.Add(new Image
            {
                Source = new BitmapImage(new Uri("ms-appx:///Assets/haven-mark.png")),
                Width = 32, Height = 32,
            });
            content.Children.Add(_awakeWindowText);
            var button = new Button { Content = content, Padding = new Thickness(10, 4, 10, 4) };
            button.Click += (_, _) => Activate();
            _awakeWindow = new Window { Title = "HAVEN voice status", Content = button };
            _awakeWindow.Closed += (_, _) => { _awakeWindow = null; _awakeWindowText = null; };
            _awakeWindow.AppWindow.SetIcon(System.IO.Path.Combine(AppContext.BaseDirectory, "Assets", "haven.ico"));
            if (_awakeWindow.AppWindow.Presenter is OverlappedPresenter presenter)
            {
                presenter.SetBorderAndTitleBar(false, false);
                presenter.IsAlwaysOnTop = true;
                presenter.IsResizable = false;
            }
            _awakeWindow.AppWindow.Resize(new SizeInt32(230, 56));
            var area = DisplayArea.GetFromWindowId(_awakeWindow.AppWindow.Id, DisplayAreaFallback.Nearest).WorkArea;
            _awakeWindow.AppWindow.Move(new PointInt32(area.X + area.Width - 246, area.Y + area.Height - 72));
        }
        _awakeWindowText!.Text = label;
        if (!_awakeWindow.AppWindow.IsVisible) _awakeWindow.AppWindow.Show(false);
    }

    private void StopAwakeIndicator()
    {
        _voiceIndicatorStopped = true;
        _voiceTimer?.Stop();
        _awakeWindow?.Close();
        _awakeWindow = null;
    }
}

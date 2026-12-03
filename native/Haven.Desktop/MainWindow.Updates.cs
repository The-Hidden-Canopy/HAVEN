using System;
using Microsoft.UI.Dispatching;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Thc.UpdateNotifications;

namespace Haven.Desktop;

public sealed partial class MainWindow
{
    private readonly AppUpdateController _appUpdate = new("haven", "windows-x64");
    private ApprovedUpdateReview? _displayedUpdate;
    private DispatcherQueueTimer? _appUpdateTimer;

    // Only trusted application composition may attach the verified local
    // catalog/installed identity provider. No provider means the pill stays
    // hidden; do not substitute assembly defaults or a historical catalog.
    internal void AttachApprovedUpdateHost(IApprovedUpdateHost? host)
    {
        _appUpdate.Attach(host);
        RefreshAppUpdatePill();
    }

    private void StartAppUpdateUi()
    {
        _appUpdateTimer = DispatcherQueue.CreateTimer();
        _appUpdateTimer.Interval = TimeSpan.FromMinutes(1);
        _appUpdateTimer.Tick += (_, _) => RefreshAppUpdatePill();
        _appUpdateTimer.Start();
        Activated += (_, _) => RefreshAppUpdatePill();
        Closed += (_, _) => { _appUpdateTimer?.Stop(); _appUpdate.Attach(null); };
        RefreshAppUpdatePill();
    }

    private void RefreshAppUpdatePill()
    {
        _displayedUpdate = _appUpdate.Read(DateTimeOffset.UtcNow);
        if (_displayedUpdate is null)
        {
            AppUpdatePill.Visibility = Visibility.Collapsed;
            DragStrip.Margin = new Thickness(0);
            return;
        }
        AppUpdatePill.Content = "Update available";
        AutomationProperties.SetName(AppUpdatePill,
            $"HAVEN update {_displayedUpdate.ApprovedVersion} available; review in THC Apps");
        // Reserve room outside the drag hit region, ahead of system caption buttons.
        DragStrip.Margin = new Thickness(0, 0, 300, 0);
        AppUpdatePill.Visibility = Visibility.Visible;
    }

    private void OnAppUpdatePillClicked(object sender, RoutedEventArgs e)
    {
        _appUpdate.RequestReview(DateTimeOffset.UtcNow, _displayedUpdate);
        RefreshAppUpdatePill();
    }
}

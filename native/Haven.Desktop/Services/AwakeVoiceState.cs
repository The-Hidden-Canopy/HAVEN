namespace Haven.Desktop;

internal static class AwakeVoiceState
{
    // Only current, enabled voice observations may make an awake claim.
    public static string? Label(bool enabled, string? state) => enabled ? state switch
    {
        "wake" => "HAVEN is awake",
        "listening" => "HAVEN is listening",
        "interpreting" => "HAVEN is interpreting",
        "speaking" => "HAVEN is speaking",
        _ => null,
    } : null;
}

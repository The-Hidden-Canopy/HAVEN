using Haven.Desktop;

foreach (var state in new[] { "wake", "listening", "interpreting", "speaking" })
{
    if (AwakeVoiceState.Label(true, state) is null) throw new Exception($"Missing active state: {state}");
    if (AwakeVoiceState.Label(false, state) is not null) throw new Exception($"Disabled voice appeared active: {state}");
}
foreach (var state in new string?[] { null, "", "dormant", "unknown", "LISTENING" })
{
    if (AwakeVoiceState.Label(true, state) is not null) throw new Exception($"Unsupported state appeared active: {state}");
}
Console.WriteLine("Awake-state labels and disabled, dormant and unknown boundaries passed.");

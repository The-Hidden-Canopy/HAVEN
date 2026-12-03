using Haven.Desktop;

string current = "  synthetic task  ", status = "", sent = "";
await TaskQuickAdd.SubmitAsync(current, title => { sent = title; return Task.FromResult(true); },
    () => current, () => current = "", value => status = value);
if (sent != "synthetic task" || current != "" || !status.Contains("Someday")) throw new Exception("Acknowledged creation");

current = "keep on refusal"; status = "";
await TaskQuickAdd.SubmitAsync(current, _ => Task.FromResult(false), () => current, () => current = "", value => status = value);
if (current != "keep on refusal" || !status.Contains("before retrying")) throw new Exception("Refused creation");

current = "keep on lost response"; status = "";
await TaskQuickAdd.SubmitAsync(current, _ => throw new InvalidOperationException(), () => current, () => current = "", value => status = value);
if (current != "keep on lost response" || !status.Contains("unknown")) throw new Exception("Uncertain creation");

current = "original"; status = "";
await TaskQuickAdd.SubmitAsync(current, _ => { current = "newer edit"; return Task.FromResult(true); },
    () => current, () => current = "", value => status = value);
if (current != "newer edit" || !status.Contains("created")) throw new Exception("Concurrent edit");
Console.WriteLine("Task quick-add acknowledgement, refusal, uncertainty and concurrent edit checks passed.");

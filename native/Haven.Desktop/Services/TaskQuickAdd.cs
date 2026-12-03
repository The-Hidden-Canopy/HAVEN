namespace Haven.Desktop;

// Keeps acknowledgement, input retention and retry guidance together so that
// a lost response cannot silently erase the text or invite a blind retry.
internal static class TaskQuickAdd
{
    internal static async Task SubmitAsync(
        string input, Func<string, Task<bool>> create, Func<string> currentInput,
        Action clearInput, Action<string> showStatus)
    {
        bool acknowledged;
        try { acknowledged = await create(input.Trim()); }
        catch { acknowledged = false; }
        if (!acknowledged)
        {
            showStatus("Check the task list before retrying; the outcome may be unknown.");
            return;
        }
        if (currentInput() == input) clearInput();
        showStatus("Task created. Find undated tasks in Someday.");
    }
}

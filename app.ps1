# Local Windows interface. Uses built-in WinForms and the Python recovery engine.
param([switch]$SmokeTest)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$script:engine = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'restore.py'
$script:healthEngine = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'health.py'
$script:project = $null
$script:backup = $null
$script:outputParent = $null
$script:plan = $null
$script:result = $null

function Invoke-Engine([string[]]$engineArgs) {
    $invokeArgs = @('-B', $script:engine) + $engineArgs
    $response = & python @invokeArgs 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw $response.Trim() }
    return ($response | ConvertFrom-Json)
}
function Invoke-Health {
    $response = & python -B $script:healthEngine $script:project --details 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw $response.Trim() }
    return ($response | ConvertFrom-Json)
}
function Get-SelectedSources($grid, $plan) {
    if (-not $plan) { throw 'No active recovery plan. Scan again.' }
    $sources = @()
    foreach ($row in $grid.SelectedRows) {
        if ($null -eq $row.Tag) { throw 'Selection does not belong to the current plan.' }
        $entry = $plan.entries[[int]$row.Tag]
        if (-not $entry.recoverable -or $entry.source -ne $row.Cells['Source'].Value) {
            throw 'Selection is unavailable or stale. Scan again.'
        }
        $sources += $entry.source
    }
    return $sources
}

$form = New-Object System.Windows.Forms.Form
$form.Text = 'AgentRescue | Local Recovery'
$form.Size = New-Object System.Drawing.Size(960, 680)
$form.MinimumSize = New-Object System.Drawing.Size(760, 550)
$form.StartPosition = 'CenterScreen'
$form.Font = New-Object System.Drawing.Font('Segoe UI', 10)
$form.BackColor = [System.Drawing.Color]::FromArgb(247, 250, 252)

function New-Label([string]$text, [int]$x, [int]$y, [int]$width, [int]$height) {
    $label = New-Object System.Windows.Forms.Label
    $label.Text = $text
    $label.Location = New-Object System.Drawing.Point($x, $y)
    $label.Size = New-Object System.Drawing.Size($width, $height)
    $form.Controls.Add($label)
    return $label
}
function New-Button([string]$text, [int]$x, [int]$y, [int]$width) {
    $button = New-Object System.Windows.Forms.Button
    $button.Text = $text
    $button.Location = New-Object System.Drawing.Point($x, $y)
    $button.Size = New-Object System.Drawing.Size($width, 34)
    $button.FlatStyle = 'System'
    $form.Controls.Add($button)
    return $button
}
function Show-PathPicker([string]$title, [string]$initialPath, [string]$kind) {
    $picker = New-Object System.Windows.Forms.Form
    $picker.Text = $title
    $picker.Size = New-Object System.Drawing.Size(660, 150)
    $picker.MinimumSize = $picker.Size
    $picker.MaximumSize = $picker.Size
    $picker.StartPosition = 'CenterParent'
    $picker.FormBorderStyle = 'FixedDialog'
    $picker.MaximizeBox = $false
    $picker.MinimizeBox = $false
    $label = New-Object System.Windows.Forms.Label
    $label.Text = if ($kind -eq 'directory') { 'Paste a project folder path:' } else { 'Paste a backup ZIP file path:' }
    $label.Location = New-Object System.Drawing.Point(16, 14)
    $label.Size = New-Object System.Drawing.Size(600, 22)
    $picker.Controls.Add($label)
    $pathBox = New-Object System.Windows.Forms.TextBox
    $pathBox.Location = New-Object System.Drawing.Point(16, 42)
    $pathBox.Size = New-Object System.Drawing.Size(610, 25)
    $pathBox.Anchor = 'Top,Left,Right'
    $pathBox.Text = $initialPath
    $picker.Controls.Add($pathBox)
    $browse = New-Object System.Windows.Forms.Button
    $browse.Text = 'Browse...'
    $browse.Location = New-Object System.Drawing.Point(16, 78)
    $browse.Size = New-Object System.Drawing.Size(100, 30)
    $picker.Controls.Add($browse)
    $cancel = New-Object System.Windows.Forms.Button
    $cancel.Text = 'Cancel'
    $cancel.Location = New-Object System.Drawing.Point(432, 78)
    $cancel.Size = New-Object System.Drawing.Size(90, 30)
    $cancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $picker.Controls.Add($cancel)
    $ok = New-Object System.Windows.Forms.Button
    $ok.Text = 'Use Path'
    $ok.Location = New-Object System.Drawing.Point(536, 78)
    $ok.Size = New-Object System.Drawing.Size(90, 30)
    $ok.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $picker.Controls.Add($ok)
    $picker.AcceptButton = $ok
    $picker.CancelButton = $cancel
    $browse.Add_Click({
        if ($kind -eq 'directory') {
            $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
            $dialog.Description = 'Browse to a project folder'
            if (Test-Path -LiteralPath $pathBox.Text -PathType Container) { $dialog.SelectedPath = $pathBox.Text }
            if ($dialog.ShowDialog($picker) -eq 'OK') { $pathBox.Text = $dialog.SelectedPath }
        } else {
            $dialog = New-Object System.Windows.Forms.OpenFileDialog
            $dialog.Title = 'Browse to an authorized backup ZIP'
            $dialog.Filter = 'ZIP backup (*.zip)|*.zip'
            if (Test-Path -LiteralPath $pathBox.Text -PathType Leaf) {
                $dialog.InitialDirectory = Split-Path -Parent $pathBox.Text
                $dialog.FileName = Split-Path -Leaf $pathBox.Text
            }
            if ($dialog.ShowDialog($picker) -eq 'OK') { $pathBox.Text = $dialog.FileName }
        }
    })
    $dialogResult = $picker.ShowDialog($form)
    $chosenPath = $pathBox.Text.Trim().Trim('"')
    $picker.Dispose()
    if ($dialogResult -ne [System.Windows.Forms.DialogResult]::OK) { return $null }
    if ($kind -eq 'directory' -and (Test-Path -LiteralPath $chosenPath -PathType Container)) { return (Resolve-Path -LiteralPath $chosenPath).Path }
    if ($kind -eq 'file' -and (Test-Path -LiteralPath $chosenPath -PathType Leaf) -and [IO.Path]::GetExtension($chosenPath) -ieq '.zip') { return (Resolve-Path -LiteralPath $chosenPath).Path }
    [System.Windows.Forms.MessageBox]::Show('That path does not point to the expected existing folder or ZIP file.', 'Invalid path') | Out-Null
    return $null
}

$heading = New-Label 'AgentRescue' 24 20 500 36
$heading.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 19)
$heading.ForeColor = [System.Drawing.Color]::FromArgb(24, 55, 75)
$null = New-Label 'Local backup recovery. The source project stays untouched.' 26 58 850 26
$null = New-Label '1  Select Project and Backup' 26 98 600 26
$projectLabel = New-Label 'Project: not selected' 26 136 850 24
$backupLabel = New-Label 'Backup: not selected' 26 164 850 24
$chooseProject = New-Button 'Choose Project' 26 196 150
$chooseBackup = New-Button 'Choose Backup ZIP' 184 196 170
$scanButton = New-Button '2  Scan and Preview' 366 196 190
$null = New-Label '3  Review and Approve | select verified rows (Ctrl/Shift for multiple)' 26 248 850 25

$table = New-Object System.Windows.Forms.DataGridView
$table.Location = New-Object System.Drawing.Point(26, 280)
$table.Size = New-Object System.Drawing.Size(890, 235)
$table.Anchor = 'Top,Bottom,Left,Right'
$table.ReadOnly = $true
$table.AllowUserToAddRows = $false
$table.AllowUserToDeleteRows = $false
$table.SelectionMode = 'FullRowSelect'
$table.MultiSelect = $true
$table.RowHeadersVisible = $false
$table.AutoSizeColumnsMode = 'Fill'
$null = $table.Columns.Add('Status', 'Status')
$null = $table.Columns.Add('Source', 'Backup file')
$null = $table.Columns.Add('Destination', 'Project path for comparison')
$table.Columns | ForEach-Object { $_.SortMode = 'NotSortable' }
$table.Columns[0].FillWeight = 22
$table.Columns[1].FillWeight = 35
$table.Columns[2].FillWeight = 43
$form.Controls.Add($table)
$summary = New-Label 'Choose a project and ZIP, then scan.' 26 520 880 28
$summary.Anchor = 'Bottom,Left,Right'
$approveButton = New-Button 'Approve selected files and Recover' 26 550 320
$approveButton.Anchor = 'Bottom,Left'
$approveButton.Enabled = $false
$openButton = New-Button 'Open Recovery Folder' 356 550 210
$openButton.Anchor = 'Bottom,Left'
$openButton.Enabled = $false
$resultLabel = New-Label '4  Recover and Verify | no files recovered yet' 26 600 880 35
$resultLabel.Anchor = 'Bottom,Left,Right'

$chooseProject.Add_Click({
    $picked = Show-PathPicker 'Choose Project' $script:project 'directory'
    if ($picked) {
        $script:project = $picked
        $projectLabel.Text = "Project: $script:project"
        $script:plan = $null
        $script:result = $null
        $table.Rows.Clear()
        $summary.Text = 'Project changed. Scan again before recovery.'
        $resultLabel.Text = '4  Recover and Verify | no result for the current inputs'
        $approveButton.Enabled = $false
        $openButton.Enabled = $false
    }
})
$chooseBackup.Add_Click({
    $picked = Show-PathPicker 'Choose Backup ZIP' $script:backup 'file'
    if ($picked) {
        $script:backup = $picked
        $backupLabel.Text = "Backup: $script:backup"
        $script:plan = $null
        $script:result = $null
        $table.Rows.Clear()
        $summary.Text = 'Backup changed. Scan again before recovery.'
        $resultLabel.Text = '4  Recover and Verify | no result for the current inputs'
        $approveButton.Enabled = $false
        $openButton.Enabled = $false
    }
})
$scanButton.Add_Click({
    if (-not $script:project) {
        [System.Windows.Forms.MessageBox]::Show('Choose a project first. A ZIP backup is optional for the project health scan.', 'AgentRescue') | Out-Null
        return
    }
    try {
        $form.Cursor = 'WaitCursor'
        $health = Invoke-Health
        $script:plan = $null
        $script:result = $null
        $openButton.Enabled = $false
        $resultLabel.Text = '4  Recover and Verify | no result for the current scan'
        $table.Rows.Clear()
        $eligible = 0
        if ($script:backup) {
            $script:plan = Invoke-Engine @('preview', '--project', $script:project, '--zip', $script:backup)
            $planIndex = 0
            foreach ($entry in $script:plan.entries) {
                $index = $table.Rows.Add($entry.status, $entry.source, $entry.destination)
                $table.Rows[$index].Tag = $planIndex
                if ($entry.recoverable) { $eligible++ }
                else { $table.Rows[$index].DefaultCellStyle.ForeColor = [System.Drawing.Color]::Gray }
                $planIndex++
            }
        } else {
            foreach ($entry in $health.files) {
                $null = $table.Rows.Add($entry.status, $entry.path, '')
            }
        }
        $table.ClearSelection()
        $damaged = if ($health.status_counts.damaged) { $health.status_counts.damaged } else { 0 }
        $archiveIssue = if ($script:plan -and $script:plan.archive_issue) { " Backup tail: $($script:plan.archive_issue)." } else { '' }
        $summary.Text = "Project: $($health.files_checked) checked, $damaged structurally damaged, $($health.session_files_supplied) session file(s). Backup: $eligible verified file(s) eligible.$archiveIssue"
        $approveButton.Enabled = $eligible -gt 0
    } catch {
        $script:plan = $null
        $table.Rows.Clear()
        $summary.Text = 'Scan failed. No recovery plan is active.'
        $approveButton.Enabled = $false
        [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Scan failed') | Out-Null
    } finally { $form.Cursor = 'Default' }
})
$approveButton.Add_Click({
    try { $selected = @(Get-SelectedSources $table $script:plan) }
    catch {
        [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'AgentRescue') | Out-Null
        return
    }
    if ($selected.Count -eq 0) {
        [System.Windows.Forms.MessageBox]::Show('Select at least one verified file.', 'AgentRescue') | Out-Null
        return
    }
    $answer = [System.Windows.Forms.MessageBox]::Show(
        "Recover $($selected.Count) selected file(s) into a new folder? The source project will not be overwritten.",
        'Approve recovery', 'YesNo', 'Question')
    if ($answer -ne 'Yes') { return }
    $picked = Show-PathPicker 'Choose Output Parent Folder' $script:outputParent 'directory'
    if (-not $picked) { return }
    $script:outputParent = $picked
    $folderName = 'AgentRescue-recovered-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
    $output = Join-Path $script:outputParent $folderName
    try {
        $form.Cursor = 'WaitCursor'
        $invokeArgs = @('recover', '--project', $script:project, '--zip', $script:backup,
                        '--output', $output, '--expected-sha256', $script:plan.archive_sha256)
        foreach ($name in $selected) { $invokeArgs += @('--select', $name) }
        $script:result = Invoke-Engine $invokeArgs
        $resultLabel.Text = "Verified: $($script:result.files.Count) file(s). Output: $($script:result.output)"
        $openButton.Enabled = $true
        [System.Windows.Forms.MessageBox]::Show("Recovery verified.`nOutput: $($script:result.output)`nHandoff: $($script:result.handoff)",
                                                'AgentRescue') | Out-Null
    } catch {
        [System.Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Recovery failed') | Out-Null
    } finally { $form.Cursor = 'Default' }
})
$openButton.Add_Click({
    if ($script:result) { Start-Process -FilePath 'explorer.exe' -ArgumentList @($script:result.output) }
})

if ($SmokeTest) {
    if (@($table.Columns | Where-Object { $_.SortMode -ne 'NotSortable' }).Count -ne 0) {
        throw 'A preview column allows sorting.'
    }
    $script:plan = [pscustomobject]@{ entries = @(
        [pscustomobject]@{ source = 'first.txt'; recoverable = $true },
        [pscustomobject]@{ source = 'second.txt'; recoverable = $true }
    ) }
    $row = $table.Rows.Add('verified', 'second.txt', '')
    $table.Rows[$row].Tag = 1
    $table.Rows[$row].Selected = $true
    $chosen = @(Get-SelectedSources $table $script:plan)
    if ($chosen.Count -ne 1 -or $chosen[0] -ne 'second.txt') {
        throw 'Visual row selection did not match its immutable plan identity.'
    }
    $otherRow = $table.Rows.Add('verified', 'first.txt', '')
    $table.Rows[$otherRow].Tag = 0
    $table.Rows[$otherRow].Selected = $true
    $chosen = @(Get-SelectedSources $table $script:plan)
    if ($chosen.Count -ne 2 -or 'first.txt' -notin $chosen -or 'second.txt' -notin $chosen) {
        throw 'Multiple selected rows did not map to the correct plan entries.'
    }
    $script:plan.entries[0].recoverable = $false
    $refused = $false
    try { $null = Get-SelectedSources $table $script:plan } catch { $refused = $true }
    if (-not $refused) { throw 'An unavailable selected row was approved.' }
    $table.Rows.Clear()
    $script:plan = $null
    $timer = New-Object System.Windows.Forms.Timer
    $timer.Interval = 250
    $timer.Add_Tick({ $timer.Stop(); $form.Close() })
    $timer.Start()
}
[void]$form.ShowDialog()
$form.Dispose()
if ($SmokeTest) { Write-Output 'WinForms smoke OK' }

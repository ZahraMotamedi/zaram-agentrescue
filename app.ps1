# Local Windows interface. Uses built-in WinForms and the Python recovery engine.

param([switch]$SmokeTest)

Add-Type -AssemblyName System.Windows.Forms

Add-Type -AssemblyName System.Drawing



if (-not ("AgentRescueUI.Native" -as [type])) {

    Add-Type -ReferencedAssemblies System.Windows.Forms,System.Drawing -TypeDefinition @'



using System;

using System.Drawing;

using System.Drawing.Drawing2D;

using System.Runtime.InteropServices;

using System.Windows.Forms;

namespace AgentRescueUI {

 public sealed class ActionButton : Button {

    public string Glyph { get; set; }

    bool hover, pressed;

    protected override void OnMouseEnter(EventArgs e) { hover=true; Invalidate(); base.OnMouseEnter(e); }

    protected override void OnMouseLeave(EventArgs e) { hover=false; Invalidate(); base.OnMouseLeave(e); }

    protected override void OnMouseDown(MouseEventArgs e) { pressed=e.Button==MouseButtons.Left; Invalidate(); base.OnMouseDown(e); }

    protected override void OnMouseUp(MouseEventArgs e) { pressed=false; Invalidate(); base.OnMouseUp(e); }

    protected override void OnMouseCaptureChanged(EventArgs e) { pressed=false; Invalidate(); base.OnMouseCaptureChanged(e); }

    protected override void OnKeyDown(KeyEventArgs e) { if(e.KeyCode==Keys.Space) { pressed=true; Invalidate(); } base.OnKeyDown(e); }

    protected override void OnKeyUp(KeyEventArgs e) { pressed=false; Invalidate(); base.OnKeyUp(e); }

    protected override void OnLostFocus(EventArgs e) { pressed=false; Invalidate(); base.OnLostFocus(e); }

    protected override void OnPaint(PaintEventArgs e) {

        var g=e.Graphics;

        var surface=Parent as GlassPanel;
        g.Clear(surface!=null ? surface.Tint : Parent==null ? SystemColors.Control : Parent.BackColor);

        g.SmoothingMode=SmoothingMode.AntiAlias;

        int w=ClientSize.Width-1,h=ClientSize.Height-1;

        int d=Math.Min(Math.Min(w,h),(int)Math.Round(18*g.DpiX/96));

        if(d<2) return;

        Color fill=!Enabled ? Color.FromArgb(228,234,242) : pressed ? ControlPaint.Dark(BackColor,.18f) : hover ? (BackColor.GetBrightness()>.85f ? Color.FromArgb(229,240,255) : ControlPaint.Light(BackColor,.08f)) : BackColor;

        using(var path=new GraphicsPath())

        using(var brush=new SolidBrush(fill))

        using(var pen=new Pen(Focused && Enabled ? Color.FromArgb(29,78,216) : Color.FromArgb(135,161,197))) {

            path.AddArc(0,0,d,d,180,90); path.AddArc(w-d,0,d,d,270,90);

            path.AddArc(w-d,h-d,d,d,0,90); path.AddArc(0,h-d,d,d,90,90);

            path.CloseFigure(); g.FillPath(brush,path); g.DrawPath(pen,path);

        }

        var flags=TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|TextFormatFlags.EndEllipsis|TextFormatFlags.NoPrefix;

        TextRenderer.DrawText(g, String.IsNullOrEmpty(Glyph) ? Text : Glyph+" "+Text, Font, Rectangle.Inflate(ClientRectangle,-5,-2),

            Enabled ? ForeColor : Color.FromArgb(69,85,110), flags);

    }

 }


 public sealed class BrightForm : Form {
    public BrightForm() { DoubleBuffered=true; ResizeRedraw=true; }
    protected override void OnPaintBackground(PaintEventArgs e) {
        if(ClientSize.Width<1 || ClientSize.Height<1) return;
        using(var fill=new LinearGradientBrush(ClientRectangle,Color.FromArgb(255,249,242),Color.FromArgb(232,242,255),25f))
            e.Graphics.FillRectangle(fill,ClientRectangle);
    }
 }
 public sealed class GlassPanel : Panel {
    public GlassPanel() { DoubleBuffered=true; ResizeRedraw=true; BackColor=Color.Transparent; Outline=true; Highlight=true; }
    public Color Tint {get;set;}
    public bool Highlight {get;set;}
    public bool Outline {get;set;}
    public Color Backdrop {get;set;}
    protected override void OnPaintBackground(PaintEventArgs e) {
        if(Backdrop.IsEmpty) base.OnPaintBackground(e); else e.Graphics.Clear(Backdrop);
    }
    public void RefreshTint(Color tint) { Tint=tint; Invalidate(true); }
    public bool Shadow {get;set;}
    protected override void OnPaint(PaintEventArgs e) {
        var g=e.Graphics;
        g.SmoothingMode=SmoothingMode.AntiAlias;
        int offset=Shadow ? Math.Max(2,(int)Math.Round(4*g.DpiY/96)) : 0;
        var bounds=new Rectangle(1,1,ClientSize.Width-3,ClientSize.Height-3-offset);
        if(bounds.Width<20 || bounds.Height<20) return;
        int radius=(int)Math.Round(14*g.DpiX/96);
        if(Shadow) {
            var shadow=bounds; shadow.Offset(0,offset);
            using(var shape=Visuals.Rounded(shadow,radius))
            using(var fill=new SolidBrush(Color.FromArgb(22,39,62,99))) g.FillPath(fill,shape);
        }
        var light=Color.FromArgb(Tint.R+(255-Tint.R)/9,Tint.G+(255-Tint.G)/9,Tint.B+(255-Tint.B)/9);
        using(var shape=Visuals.Rounded(bounds,radius))
        using(var fill=new LinearGradientBrush(bounds,Highlight ? light : Tint,Tint,35f))
        using(var outline=new Pen(Color.FromArgb(213,224,240))) {
            g.FillPath(fill,shape); if(Outline) g.DrawPath(outline,shape);
        }
        bounds.Inflate(-1,-1);
        using(var shape=Visuals.Rounded(bounds,radius-1))
        using(var highlight=new Pen(Color.FromArgb(210,255,255,255))) if(Outline && Highlight) g.DrawPath(highlight,shape);
        base.OnPaint(e);
    }
 }
 public static class Visuals {
    public static GraphicsPath Rounded(Rectangle b,int r) {
        var path=new GraphicsPath();
        int d=Math.Max(2,Math.Min(2*r,Math.Min(b.Width,b.Height)));
        path.AddArc(b.X,b.Y,d,d,180,90); path.AddArc(b.Right-d,b.Y,d,d,270,90);
        path.AddArc(b.Right-d,b.Bottom-d,d,d,0,90); path.AddArc(b.X,b.Bottom-d,d,d,90,90);
        path.CloseFigure(); return path;
    }
    public static void Icon(Graphics g, Rectangle b, Color color, int kind) {
        g.SmoothingMode=SmoothingMode.AntiAlias;
        using(var wash=new SolidBrush(Color.FromArgb(32,color)))
        using(var pen=new Pen(color,Math.Max(1f,2f*g.DpiX/96))) {
            g.FillEllipse(wash,b);
            float x=b.X+b.Width*.28f,y=b.Y+b.Height*.25f,w=b.Width*.44f,h=b.Height*.50f;
            if(kind==1) {
                g.DrawRectangle(pen,x,y,w,h);
                g.DrawLines(pen,new[]{new PointF(x+w*.16f,y+h*.54f),new PointF(x+w*.43f,y+h*.78f),new PointF(x+w*.86f,y+h*.25f)});
            } else if(kind==2) {
                g.DrawPolygon(pen,new[]{new PointF(x+w*.5f,y),new PointF(x+w,y+h),new PointF(x,y+h)});
                g.DrawLine(pen,x+w*.5f,y+h*.34f,x+w*.5f,y+h*.63f);
                g.DrawLine(pen,x+w*.5f,y+h*.75f,x+w*.5f,y+h*.82f);
            } else {
                g.DrawPolygon(pen,new[]{new PointF(x,y),new PointF(x+w*.64f,y),new PointF(x+w,y+h*.32f),new PointF(x+w,y+h),new PointF(x,y+h)});
                g.DrawLines(pen,new[]{new PointF(x+w*.64f,y),new PointF(x+w*.64f,y+h*.32f),new PointF(x+w,y+h*.32f)});
            }
        }
    }
 }

 public sealed class ReportBox : UserControl {
    sealed class Document : TextBox {
        public event EventHandler ViewChanged;
        public Action<int> ScrollWheel;
        protected override void WndProc(ref Message m) {
            if(m.Msg==0x20A && ScrollWheel!=null) {
                ScrollWheel(unchecked((short)(m.WParam.ToInt64() >> 16))); return;
            }
            base.WndProc(ref m);
            if(m.Msg==0x115 || m.Msg==0x20A || m.Msg==0x100 || m.Msg==0x101 || m.Msg==0x202) {
                var changed=ViewChanged; if(changed!=null) changed(this,EventArgs.Empty);
            }
        }
    }
    readonly Document document=new Document();
    readonly Control rail=new Control();
    bool dragging;
    int grab;
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr hwnd,int message,IntPtr wparam,IntPtr lparam);
    int Query(int message) { return document.IsHandleCreated ? SendMessage(document.Handle,message,IntPtr.Zero,IntPtr.Zero).ToInt32() : 0; }
    int VisibleLines { get { return Math.Max(1,document.ClientSize.Height/document.Font.Height); } }
    int LastTop { get { return Math.Max(0,Query(0xBA)-VisibleLines); } }
    int TopLine { get { return Query(0xCE); } }
    bool AtEnd {
        get {
            if(document.TextLength==0) return true;
            var end=document.GetPositionFromCharIndex(document.TextLength-1);
            return end.Y>=0 && end.Y+document.Font.Height<=document.ClientSize.Height+2;
        }
    }
    public string[] Lines { get { return document.Lines; } set { document.Lines=value; rail.Invalidate(); } }
    public override string Text { get { return document==null ? base.Text : document.Text; }
        set { if(document==null) base.Text=value; else document.Text=value; } }
    public void Clear() { document.Clear(); rail.Invalidate(); }
    public ReportBox() {
        document.ReadOnly=true; document.Multiline=true; document.WordWrap=true;
        document.BorderStyle=BorderStyle.None; document.ScrollBars=ScrollBars.None;
        document.Dock=DockStyle.Fill;
        rail.Dock=DockStyle.Right; rail.Width=14;
        rail.AccessibleName="Report scroll track";
        rail.TabStop=false;
        Controls.Add(document); Controls.Add(rail);
        document.ScrollWheel=delta=>ScrollTo(TopLine-delta/120*3);
        document.TextChanged+=(sender,e)=>rail.Invalidate();
        document.ViewChanged+=(sender,e)=>rail.Invalidate();
        document.SizeChanged+=(sender,e)=>rail.Invalidate();
        rail.Paint+=PaintRail;
        rail.MouseDown+=StartDrag;
        rail.MouseMove+=(sender,e)=>{ if(dragging) Jump(e.Y-grab); };
        rail.MouseUp+=(sender,e)=>{ dragging=false; rail.Capture=false; };
        rail.MouseCaptureChanged+=(sender,e)=>{ if(!rail.Capture) dragging=false; };
        rail.MouseWheel+=(sender,e)=>ScrollTo(TopLine-e.Delta/120*3);
    }
    protected override void OnForeColorChanged(EventArgs e) { base.OnForeColorChanged(e); if(document!=null) document.ForeColor=ForeColor; }
    protected override void OnBackColorChanged(EventArgs e) { base.OnBackColorChanged(e); if(document!=null) document.BackColor=BackColor; }
    Rectangle Thumb() {
        int height=Math.Max(0,rail.Height-4), lines=Query(0xBA), max=LastTop;
        int thumb=max==0 ? height : Math.Min(height,Math.Max(20,height*VisibleLines/Math.Max(1,lines)));
        int displayedTop=AtEnd ? max : Math.Min(TopLine,max);
        int top=max==0 ? 2 : 2+(height-thumb)*displayedTop/max;
        return new Rectangle(3,top,Math.Max(0,rail.Width-6),thumb);
    }
    void PaintRail(object sender,PaintEventArgs e) {
        e.Graphics.Clear(Color.FromArgb(239,245,253));
        var b=Thumb();
        if(b.Width<2 || b.Height<2 || LastTop==0) return;
        e.Graphics.SmoothingMode=SmoothingMode.AntiAlias;
        using(var path=Visuals.Rounded(b,4))
        using(var fill=new SolidBrush(Color.FromArgb(137,164,199))) e.Graphics.FillPath(fill,path);
    }
    void StartDrag(object sender,MouseEventArgs e) {
        if(e.Button!=MouseButtons.Left || LastTop==0) return;
        var thumb=Thumb();
        grab=thumb.Contains(e.Location) ? e.Y-thumb.Y : thumb.Height/2;
        dragging=true; rail.Capture=true; Jump(e.Y-grab);
    }
    void Jump(int y) {
        int span=rail.Height-4-Thumb().Height;
        if(span>0) ScrollTo((int)Math.Round((y-2)*(double)LastTop/span));
    }
    void ScrollTo(int target) {
        int delta=Math.Max(0,Math.Min(target,LastTop))-TopLine;
        if(delta!=0) SendMessage(document.Handle,0xB6,IntPtr.Zero,(IntPtr)delta);
        rail.Invalidate();
    }
 }
 public static class Native {

    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr hwnd,int attr,ref int value,int size);

    [DllImport("uxtheme.dll",CharSet=CharSet.Unicode)] static extern int SetWindowTheme(IntPtr hwnd,string app,string id);

    public static void DarkCaption(IntPtr hwnd) {

        int on=1, caption=0x533624, white=0xFFFFFF;

        if(DwmSetWindowAttribute(hwnd,20,ref on,4)!=0) DwmSetWindowAttribute(hwnd,19,ref on,4);

        DwmSetWindowAttribute(hwnd,35,ref caption,4);

        DwmSetWindowAttribute(hwnd,36,ref white,4);

    }
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr hwnd,int attr,out int value,int size);
    public static string MainCaption(IntPtr hwnd) {
        int navy=0x533624, white=0xFFFFFF, rounded=2, systemDefault=-1, applied;
        int captionHr=DwmSetWindowAttribute(hwnd,35,ref navy,4);
        int textHr=captionHr==0 ? DwmSetWindowAttribute(hwnd,36,ref white,4) : captionHr;
        if(captionHr==0 && textHr==0) {
            DwmSetWindowAttribute(hwnd,34,ref navy,4);
            DwmSetWindowAttribute(hwnd,33,ref rounded,4);
        } else {
            // Restore a matched system pair if either explicit color is unavailable.
            DwmSetWindowAttribute(hwnd,35,ref systemDefault,4);
            DwmSetWindowAttribute(hwnd,36,ref systemDefault,4);
        }
        int readHr=DwmGetWindowAttribute(hwnd,35,out applied,4);
        return String.Format("caption=0x{0:X8} text=0x{1:X8} read=0x{2:X8} color=0x{3:X8}",captionHr,textHr,readHr,applied);
    }


    public static void DarkScroll(IntPtr hwnd) { SetWindowTheme(hwnd,"DarkMode_Explorer",null); }



    // Preserve native vtable order, including unused members before GetResult.

    [ComImport,Guid("42f85136-db7e-439c-85f1-e4075d135fc8"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]

    interface FileDialog {

        [PreserveSig] int Show(IntPtr owner);

        void SetFileTypes(uint count,IntPtr specs); void SetFileTypeIndex(uint index); void GetFileTypeIndex(out uint index);

        void Advise(IntPtr events,out uint cookie); void Unadvise(uint cookie);

        void SetOptions(uint options); void GetOptions(out uint options);

        void SetDefaultFolder(ShellItem folder); void SetFolder(ShellItem folder);

        void GetFolder(out ShellItem folder); void GetCurrentSelection(out ShellItem item);

        void SetFileName([MarshalAs(UnmanagedType.LPWStr)]string name); void GetFileName(out IntPtr name);

        void SetTitle([MarshalAs(UnmanagedType.LPWStr)]string text);

        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)]string text);

        void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)]string text);

        void GetResult(out ShellItem item);

    }

    [ComImport,Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]

    interface ShellItem {

        void BindToHandler(IntPtr context,ref Guid handler,ref Guid iid,out IntPtr result);

        void GetParent(out ShellItem parent); void GetDisplayName(uint kind,out IntPtr path);

    }

    [DllImport("shell32.dll",CharSet=CharSet.Unicode)]

    static extern int SHCreateItemFromParsingName(string path,IntPtr context,ref Guid iid,out ShellItem item);

    public static string PickFolder(IntPtr owner,string title,string initial) {

        var dialog=(FileDialog)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("dc1c5a9c-e88a-4dde-a5a1-60f82a20aef7")));

        ShellItem folder=null,item=null;

        IntPtr path=IntPtr.Zero;

        try {

            const uint pickFolders=0x20, forceFileSystem=0x40, pathMustExist=0x800, noChangeDir=8;

            uint flags;

            dialog.GetOptions(out flags);

            dialog.SetOptions(flags|pickFolders|forceFileSystem|pathMustExist|noChangeDir);

            dialog.SetTitle(title);

            dialog.SetOkButtonLabel("Select Folder");

            if(!String.IsNullOrEmpty(initial)) {

                Guid iid=typeof(ShellItem).GUID;

                if(SHCreateItemFromParsingName(initial,IntPtr.Zero,ref iid,out folder)==0) dialog.SetDefaultFolder(folder);

            }

            int hr=dialog.Show(owner);

            if(hr==unchecked((int)0x800704C7)) return null;

            Marshal.ThrowExceptionForHR(hr);

            dialog.GetResult(out item);

            item.GetDisplayName(0x80058000,out path);

            return Marshal.PtrToStringUni(path);

        } finally {

            if(path!=IntPtr.Zero) Marshal.FreeCoTaskMem(path);

            if(item!=null) Marshal.ReleaseComObject(item);

            if(folder!=null) Marshal.ReleaseComObject(folder);

            Marshal.ReleaseComObject(dialog);

        }

    }

 }

}



'@ -ErrorAction Stop

}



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



$form = New-Object AgentRescueUI.BrightForm

$form.Text = 'AgentRescue | Local Recovery'

$form.ClientSize = New-Object System.Drawing.Size(1130, 750)

$form.MinimumSize = New-Object System.Drawing.Size(1020, 720)

$form.AutoScaleMode = 'Dpi'

$form.AutoScaleDimensions = New-Object System.Drawing.SizeF(96, 96)

$form.StartPosition = 'CenterScreen'

$form.Font = New-Object System.Drawing.Font('Segoe UI', 10)

function Color([string]$hex) { [System.Drawing.ColorTranslator]::FromHtml($hex) }

$navy = Color '#FFF9F2'

$slate = Color '#FFFFFF'

$edge = Color '#D5E0F0'

$ink = Color '#17243A'

$muted = Color '#465875'

$blue = Color '#1D4ED8'

$purple = Color '#6D28D9'

$mint = Color '#0F766E'

$amber = Color '#B45309'

$red = Color '#9F2444'

$green = Color '#087054'

$form.BackColor = $navy

$form.ForeColor = $ink

$form.Add_HandleCreated({ param($sender, $eventArgs) $script:captionStatus = [AgentRescueUI.Native]::MainCaption($sender.Handle) })
$form.Add_Shown({ param($sender, $eventArgs) $script:captionStatus = [AgentRescueUI.Native]::MainCaption($sender.Handle) })



function Style-Button($button, $background, $foreground) {

    $button.FlatStyle = 'Flat'

    $button.FlatAppearance.BorderColor = $edge

    $button.BackColor = $background

    $button.ForeColor = $foreground

    $button.UseVisualStyleBackColor = $false

}



function New-Label([string]$text, [int]$x, [int]$y, [int]$width, [int]$height) {

    $label = New-Object System.Windows.Forms.Label

    $label.Text = $text
    $label.BackColor = [System.Drawing.Color]::Transparent

    $label.UseMnemonic = $false

    $label.Location = New-Object System.Drawing.Point($x, $y)

    $label.Size = New-Object System.Drawing.Size($width, $height)

    $form.Controls.Add($label)

    return $label

}

function New-Button([string]$text, [int]$x, [int]$y, [int]$width) {

    $button = New-Object AgentRescueUI.ActionButton

    $button.Text = $text

    $button.Location = New-Object System.Drawing.Point($x, $y)

    $button.Size = New-Object System.Drawing.Size($width, 34)

    Style-Button $button (Color '#FFFCF7') $ink
    $button.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 10)

    $form.Controls.Add($button)

    return $button

}

function Show-ThemedDialog([string]$title, [string]$message, [switch]$confirm) {

    $dialog = New-Object System.Windows.Forms.Form

    $dialog.Text = $title

    $dialog.Font = $form.Font

    $dialog.BackColor = $slate

    $dialog.ForeColor = $ink

    $dialog.StartPosition = 'CenterParent'

    $dialog.FormBorderStyle = 'FixedDialog'

    $dialog.ShowInTaskbar = $false

    $dialog.MaximizeBox = $false

    $dialog.MinimizeBox = $false

    $dialog.AutoScaleMode = 'Dpi'

    $dialog.AutoScaleDimensions = [System.Drawing.SizeF]::new(96, 96)

    $dialog.ClientSize = [System.Drawing.Size]::new(490, 200)

    $dialog.Add_HandleCreated({ param($sender, $eventArgs) [AgentRescueUI.Native]::DarkCaption($sender.Handle) })

    $body = New-Object System.Windows.Forms.TextBox

    $body.SetBounds(18, 19, 454, 114)

    $body.Multiline = $true

    $body.ReadOnly = $true

    $body.TabStop = $false

    $body.ScrollBars = if ($message.Length -gt 300) { 'Vertical' } else { 'None' }

    $body.BorderStyle = 'None'

    $body.BackColor = $slate

    $body.ForeColor = $ink

    $body.Text = $message

    $dialog.Controls.Add($body)

    $dismiss = New-Object AgentRescueUI.ActionButton

    $dismiss.Text = if ($confirm) { 'Cancel' } else { 'Close' }

    $dismiss.DialogResult = 'Cancel'

    $dismiss.SetBounds(243, 145, 105, 38)

    Style-Button $dismiss (Color '#F3F7FD') $ink

    $dialog.Controls.Add($dismiss)

    $dialog.AcceptButton = $dismiss

    $dialog.CancelButton = $dismiss

    $dialog.ActiveControl = $dismiss

    if ($confirm) {

        $allow = New-Object AgentRescueUI.ActionButton

        $allow.Text = 'Recover'

        $allow.Glyph = [string][char]0x2713

        $allow.DialogResult = 'Yes'

        $allow.SetBounds(359, 145, 113, 38)

        Style-Button $allow $mint ([System.Drawing.Color]::White)

        $dialog.Controls.Add($allow)

    }

    try { return $dialog.ShowDialog($form) }

    finally { $dialog.Dispose() }

}



function Show-PathPicker([string]$title, [string]$initialPath, [string]$kind) {

    try {

        if ($kind -eq 'directory') {

            $chosenPath = [AgentRescueUI.Native]::PickFolder($form.Handle, $title, $initialPath)

        } else {

            $dialog = New-Object System.Windows.Forms.OpenFileDialog

            try {

                $dialog.Title = $title

                $dialog.Filter = 'ZIP backup (*.zip)|*.zip'

                $dialog.CheckFileExists = $true

                $dialog.CheckPathExists = $true

                $dialog.RestoreDirectory = $true

                $dialog.AutoUpgradeEnabled = $true

                if ($initialPath -and (Test-Path -LiteralPath $initialPath -PathType Leaf)) {

                    $dialog.InitialDirectory = Split-Path -Parent $initialPath

                    $dialog.FileName = Split-Path -Leaf $initialPath

                }

                if ($dialog.ShowDialog($form) -ne 'OK') { return }

                $chosenPath = $dialog.FileName

            } finally { $dialog.Dispose() }

        }

        if (-not $chosenPath) { return }

        if ($kind -eq 'directory' -and (Test-Path -LiteralPath $chosenPath -PathType Container)) {

            return (Resolve-Path -LiteralPath $chosenPath).Path

        }

        if ($kind -eq 'file' -and [IO.Path]::GetExtension($chosenPath) -ieq '.zip' -and

            (Test-Path -LiteralPath $chosenPath -PathType Leaf)) {

            return (Resolve-Path -LiteralPath $chosenPath).Path

        }

        Show-ThemedDialog 'Invalid path' 'Choose an existing folder or a ZIP file, as requested.' | Out-Null

    } catch {

        Show-ThemedDialog 'Could not open Browse' $_.Exception.Message | Out-Null

    }

}



function New-Card([int]$x, [int]$y, [int]$width, [int]$height) {

    $card = New-Object AgentRescueUI.GlassPanel
    $card.SetBounds($x, $y, $width, $height)
    $card.Tint = $slate
    $card.Shadow = $true
    $form.Controls.Add($card)

    return $card

}

function Add-CardLabel($card, [string]$caption, [int]$x, [int]$y, [int]$width, [int]$height) {

    $label = New-Label $caption $x $y $width $height

    $card.Controls.Add($label)

    return $label

}



$sidebar = New-Card 0 0 207 750
$sidebar.Outline = $false
$sidebar.Highlight = $false
$sidebar.Backdrop = [System.Drawing.Color]::Empty
$sidebar.Tint = Color '#243653'
$sidebar.BackColor = [System.Drawing.Color]::Transparent
$sidebar.Shadow = $false

$sidebar.Anchor = 'Top,Bottom,Left'

$brand = Add-CardLabel $sidebar 'Agent' 17 20 86 38
$brandAccent = Add-CardLabel $sidebar 'Rescue' 96 20 105 38
$brandAccent.Font = New-Object System.Drawing.Font('Segoe UI', 19, [System.Drawing.FontStyle]::Bold)
$brandAccent.ForeColor = Color '#5EEADB'

$brand.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 18)

$brand.ForeColor = [System.Drawing.Color]::White

$brandLine = Add-CardLabel $sidebar 'ZARAM LABS' 16 58 165 24

$brandLine.ForeColor = Color '#D8E9FC'

$steps = @()

$stepNames = @('Choose inputs', 'Scan & preview', 'Review & approve', 'Recover & verify')
for ($i=0; $i -lt $stepNames.Count; $i++) {
    $pill = New-Object AgentRescueUI.GlassPanel
    $pill.SetBounds(9, (108 + 48*$i), 187, 39)
    $pill.Outline = $false
    $pill.Highlight = $false
    $pill.BackColor = Color '#243653'
    $pill.Tint = $pill.BackColor
    $pill.Backdrop = Color '#243653'
    $sidebar.Controls.Add($pill)
    $step = Add-CardLabel $pill $stepNames[$i] 38 4 137 30
    $step.TextAlign = 'MiddleLeft'
    $step.ForeColor = [System.Drawing.Color]::White
    $step.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 10)
    $badge = Add-CardLabel $pill ([string][char](0x2776+$i)) 8 3 28 32
    $badge.TextAlign = 'MiddleCenter'
    $badge.Font = New-Object System.Drawing.Font('Segoe UI Symbol', 14)
    $badge.ForeColor = Color '#E5F4FF'
    $steps += $pill
}
$offline = Add-CardLabel $sidebar 'Local-first / Offline' 15 682 165 25

$offline.Anchor = 'Left,Bottom'

$offline.ForeColor = Color '#EAF3FF'

function Show-Step([int]$index) {
    for ($i=0; $i -lt $steps.Count; $i++) {
        $stepTint = if ($i -eq $index) { Color '#0F766E' } else { $sidebar.Tint }
        $steps[$i].BackColor = $stepTint
        $steps[$i].RefreshTint($stepTint)
        foreach ($label in $steps[$i].Controls) { $label.BackColor = $stepTint }
    }
}

Show-Step 0



$heading = New-Label 'Review recovery plan' 225 16 700 42

$heading.Font = New-Object System.Drawing.Font('Segoe UI', 26, [System.Drawing.FontStyle]::Bold)

$caption = New-Label 'Verify files from a local backup. Your original project stays protected.' 227 62 740 25

$caption.ForeColor = $muted

$projectCard = New-Card 225 96 298 74
$projectCard.Tint = Color '#E3EEFE'

$backupCard = New-Card 534 96 298 74
$backupCard.Tint = Color '#E3EEFE'

$null = Add-CardLabel $projectCard 'Project folder' 12 8 175 22

$null = Add-CardLabel $backupCard 'Backup ZIP (optional for scan)' 12 8 270 22

$projectLabel = Add-CardLabel $projectCard 'No project selected' 12 38 183 23

$backupLabel = Add-CardLabel $backupCard 'No backup selected' 12 38 183 23

$projectLabel.AutoEllipsis = $true

$backupLabel.AutoEllipsis = $true

$pathsTip = New-Object System.Windows.Forms.ToolTip

$chooseProject = New-Button 'Browse' 203 32 83

$chooseProject.Glyph = [string][char]0x25B8

$chooseBackup = New-Button 'Browse' 203 32 83

$chooseBackup.Glyph = [string][char]0x25B8

$chooseProject.AccessibleName = 'Choose project folder'

$chooseBackup.AccessibleName = 'Choose backup ZIP'

$projectCard.Controls.Add($chooseProject)

$backupCard.Controls.Add($chooseBackup)

$scanButton = New-Button 'Scan & preview' 845 112 148

$scanButton.Glyph = [string][char]0x25B6

Style-Button $scanButton $blue ([System.Drawing.Color]::White)

$scanButton.Enabled = $false



$counts = @()
$countCards = @()

$titles = @('Eligible files', 'Selected files', 'Selected differences')

$countColors = @($blue, $purple, $amber)

$cardTints = @((Color '#DBEAFE'), (Color '#E9DDFF'), (Color '#FFE5C8'))

for ($i=0; $i -lt $titles.Count; $i++) {

    $card = New-Card (225 + 257*$i) 177 246 68

    $card.Tint = $cardTints[$i]
    $card.Tag = [pscustomobject]@{ Index = $i; Accent = $countColors[$i] }
    $card.Add_Paint({
        param($sender, $eventArgs)
        $size = [int](48 * $eventArgs.Graphics.DpiX / 96)
        [AgentRescueUI.Visuals]::Icon($eventArgs.Graphics, [System.Drawing.Rectangle]::new(12, 9, $size, $size), $sender.Tag.Accent, $sender.Tag.Index)
    })
    $cardTitle = Add-CardLabel $card $titles[$i] 70 7 172 23
    $cardTitle.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 10)
    $number = Add-CardLabel $card '0' 70 24 155 40
    $number.ForeColor = $countColors[$i]
    $number.Font = New-Object System.Drawing.Font('Segoe UI', 24, [System.Drawing.FontStyle]::Bold)
    $counts += $number
    $countCards += $card

}

$previewTitle = New-Label 'Preview files' 225 255 170 29

$previewTitle.Font = New-Object System.Drawing.Font('Segoe UI Semibold', 16)

$hint = New-Label 'Select eligible rows. Use Ctrl or Shift to select more than one.' 404 259 570 22

$hint.ForeColor = $muted



$table = New-Object System.Windows.Forms.DataGridView

$table.Location = New-Object System.Drawing.Point(225, 292)

$table.Size = New-Object System.Drawing.Size(891, 232)

$table.Anchor = 'Top,Bottom,Left,Right'

$table.ReadOnly = $true

$table.AllowUserToAddRows = $false

$table.AllowUserToDeleteRows = $false

$table.SelectionMode = 'FullRowSelect'

$table.MultiSelect = $true

$table.RowHeadersVisible = $false

$table.AutoSizeColumnsMode = 'Fill'

$null = $table.Columns.Add('Status', 'Status')

$null = $table.Columns.Add('Source', 'Source file')

$null = $table.Columns.Add('Destination', 'Project path for comparison')

$table.Columns | ForEach-Object { $_.SortMode = 'NotSortable' }

$table.Columns[0].FillWeight = 28

$table.Columns[1].FillWeight = 31

$table.Columns[2].FillWeight = 41

$table.BackgroundColor = $slate

$table.GridColor = $edge

$table.BorderStyle = 'None'

$table.CellBorderStyle = 'SingleHorizontal'

$table.ColumnHeadersBorderStyle = 'Single'

$table.EnableHeadersVisualStyles = $false

$table.ColumnHeadersDefaultCellStyle.BackColor = Color '#EAF2FC'

$table.ColumnHeadersDefaultCellStyle.ForeColor = $ink

$table.DefaultCellStyle.BackColor = $slate

$table.DefaultCellStyle.ForeColor = $ink

$table.DefaultCellStyle.SelectionBackColor = Color '#D5FAF5'

$table.DefaultCellStyle.SelectionForeColor = $ink

$table.RowTemplate.Height = 33
$table.ColumnHeadersHeight = 32

$table.Add_CellPainting({
    param($grid, $eventArgs)
    if ($eventArgs.RowIndex -lt 0 -or $eventArgs.ColumnIndex -lt 0) { return }
    $rect = $eventArgs.CellBounds
    $selected = $grid.Rows[$eventArgs.RowIndex].Selected
    $eventArgs.PaintBackground($rect, $true)
    $raw = [string]$eventArgs.Value
    $gfx = $eventArgs.Graphics
    $flags = [System.Windows.Forms.TextFormatFlags]'VerticalCenter,EndEllipsis,SingleLine,NoPrefix'
    $bounds = [System.Drawing.Rectangle]::Inflate($rect, -9, -2)
    if ($eventArgs.ColumnIndex -eq 0 -and $raw) {
        $label = $raw.Replace('_',' ')
        $pair = switch -Regex ($raw) {
            'different_from_project' { '#FFE0A6','#7E3307'; break }
            'missing_in_project' { '#DBEAFE','#173E92'; break }
            'matches_project|verified|healthy' { '#D4F5E5','#085739'; break }
            'damaged|corrupt|unreadable|unsafe' { '#FFE0E7','#892241'; break }
            default { '#EAF0F8','#374964' }
        }
        $measure = [System.Windows.Forms.TextRenderer]::MeasureText($label,$grid.Font)
        $badgeHeight = [Math]::Min($bounds.Height-2,$measure.Height+5)
        $badge = [System.Drawing.Rectangle]::new($bounds.X,($bounds.Y+[int](($bounds.Height-$badgeHeight)/2)),[Math]::Min($bounds.Width,$measure.Width+15),$badgeHeight)
        if ($badge.Width -gt 6 -and $badge.Height -gt 6) {
            $shape = [AgentRescueUI.Visuals]::Rounded($badge,10)
            $brush = New-Object System.Drawing.SolidBrush((Color $pair[0]))
            try { $gfx.FillPath($brush,$shape) } finally { $brush.Dispose(); $shape.Dispose() }
            $badge.Inflate(-5,0)
            [System.Windows.Forms.TextRenderer]::DrawText($gfx,$label,$grid.Font,$badge,(Color $pair[1]),$flags)
        }
    } elseif ($eventArgs.ColumnIndex -eq 1 -and $raw) {
        $accent = switch ([IO.Path]::GetExtension($raw)) {
            '.json' { $blue }; '.py' { $amber }; '.md' { $purple }; '.css' { $red }; default { $mint }
        }
        $iconSize = [Math]::Min(26,$bounds.Height)
        [AgentRescueUI.Visuals]::Icon($gfx,[System.Drawing.Rectangle]::new($bounds.X,($bounds.Y+[int](($bounds.Height-$iconSize)/2)),$iconSize,$iconSize),$accent,0)
        $bounds.X += $iconSize + 6
        $bounds.Width -= $iconSize + 6
        if ($bounds.Width -gt 0) { [System.Windows.Forms.TextRenderer]::DrawText($gfx,$raw,$grid.Font,$bounds,$ink,$flags) }
    } else {
        $eventArgs.PaintContent($rect)
    }
    if ($selected) {
        $rule = New-Object System.Drawing.Pen((Color '#0D9488'))
        try {
            $gfx.DrawLine($rule,$rect.Left,$rect.Top,$rect.Right,$rect.Top)
            $gfx.DrawLine($rule,$rect.Left,($rect.Bottom-1),$rect.Right,($rect.Bottom-1))
            if ($eventArgs.ColumnIndex -eq 0) { $gfx.DrawLine($rule,$rect.Left,$rect.Top,$rect.Left,$rect.Bottom) }
            if ($eventArgs.ColumnIndex -eq $grid.Columns.Count-1) { $gfx.DrawLine($rule,($rect.Right-1),$rect.Top,($rect.Right-1),$rect.Bottom) }
        } finally { $rule.Dispose() }
    }
    $eventArgs.Handled = $true
})
$form.Controls.Add($table)

$summary = New-Label 'Choose a project and scan.' 225 530 891 25

$summary.Anchor = 'Bottom,Left,Right'

$summary.ForeColor = $muted

$shareBox = New-Object System.Windows.Forms.CheckBox

$shareBox.Text = 'Shareable status JSON'

$shareBox.Checked = $true

$shareBox.SetBounds(225, 562, 225, 34)

$shareBox.Anchor = 'Bottom,Left'
$shareBox.BackColor = [System.Drawing.Color]::Transparent

$form.Controls.Add($shareBox)

$approveButton = New-Button 'Approve selected files & recover' 456 562 303

$approveButton.Glyph = [string][char]0x2713

$approveButton.Anchor = 'Bottom,Left'

Style-Button $approveButton $mint ([System.Drawing.Color]::White)

$approveButton.Enabled = $false

$openButton = New-Button 'Open Recovery Folder' 772 562 208

$openButton.Glyph = [string][char]0x2197

$openButton.Anchor = 'Bottom,Left'

$openButton.Enabled = $false

$resultLabel = New-Label 'Recovery result' 225 604 891 24

$resultLabel.Anchor = 'Bottom,Left,Right'

$resultPaths = New-Object AgentRescueUI.ReportBox

$resultPaths.SetBounds(225, 632, 891, 105)

$resultPaths.Anchor = 'Bottom,Left,Right'

$resultPaths.BackColor = $slate

$resultPaths.ForeColor = $ink

$form.Controls.Add($resultPaths)
$chooseProject.Anchor = 'Top,Right'
$chooseBackup.Anchor = 'Top,Right'
$projectLabel.Anchor = 'Top,Left,Right'
$backupLabel.Anchor = 'Top,Left,Right'
$form.Add_Layout({
    $scale = $projectCard.Height / 74.0
    $gap = [int](11*$scale)
    $edgeRight = $table.Right
    $width = $edgeRight - $projectCard.Left
    $scanWidth = [int](148*$scale)
    $inputWidth = [int][Math]::Floor(($width-$scanWidth-2*$gap)/2)
    if ($inputWidth -lt [int](290*$scale)) { return }
    $projectCard.Width = $inputWidth
    $backupCard.Left = $projectCard.Right + $gap
    $backupCard.Width = $inputWidth
    $scanButton.Left = $edgeRight - $scanWidth
    $cardWidth = [int][Math]::Floor(($width-2*$gap)/3)
    for ($i=0; $i -lt $countCards.Count; $i++) {
        $countCards[$i].Left = $projectCard.Left + $i*($cardWidth+$gap)
        $countCards[$i].Width = $cardWidth
    }
    $openButton.Left = $edgeRight - $openButton.Width
    $approveButton.Left = $openButton.Left - $gap - $approveButton.Width
})




function Update-Counts {

    $entries = @()

    if ($script:plan) { $entries = @($script:plan.entries) }

    $counts[0].Text = [string]@($entries | Where-Object recoverable).Count

    $selected = @()

    try { $selected = @(Get-SelectedSources $table $script:plan) } catch { }

    $counts[1].Text = [string]$selected.Count

    $counts[2].Text = [string]@($entries | Where-Object {

        $_.status -eq 'different_from_project' -and $_.source -cin $selected

    }).Count

    $approveButton.Enabled = $selected.Count -gt 0

}

$table.Add_SelectionChanged({ Update-Counts })



function Reset-Result {

    $script:result = $null

    $openButton.Enabled = $false

    $resultLabel.Text = 'Recovery result'

    $resultLabel.ForeColor = $muted
    $resultLabel.BackColor = [System.Drawing.Color]::Transparent

    $resultPaths.Clear()

}



function Show-RecoveryResult($run) {

    $script:result = $run

    $integrity = if ($run.source_project_unchanged -eq $true) { 'unchanged' }

                 elseif ($run.source_project_unchanged -eq $false) { 'changed' }

                 else { 'unknown' }

    $resultLabel.Text = "$($run.outcome): $($run.recovered_count) verified / $($run.failed_count) not recovered  |  Source: $integrity"

    $resultLabel.BackColor = switch ($run.outcome) {
        'failed' { Color '#FFE0E7' }
        'partial' { Color '#FFE5C8' }
        default { Color '#D4F5E5' }
    }
    $resultLabel.ForeColor = if ($run.outcome -eq 'failed') { $red }

                             elseif ($run.outcome -ne 'completed' -or $integrity -ne 'unchanged') { $amber }

                             else { $green }

    $jsonPath = if ($run.shareable_status) { $run.shareable_status } else { 'Not requested' }

    $resultPaths.Lines = @("Output: $($run.output)", "Private handoff: $($run.handoff)", "Shareable JSON: $jsonPath")

    $openButton.Enabled = $true

    Show-Step 3

}



$chooseProject.Add_Click({

    $picked = Show-PathPicker 'Choose Project' $script:project 'directory'

    if ($picked) {

        $script:project = $picked

        $projectLabel.Text = Split-Path -Leaf $script:project

        if (-not $projectLabel.Text) { $projectLabel.Text = $script:project }

        $pathsTip.SetToolTip($projectLabel, $script:project)

        $scanButton.Enabled = $true

        Show-Step 1

        $script:plan = $null

        $script:result = $null

        $table.Rows.Clear()

        $summary.Text = 'Project changed. Scan again before recovery.'

        Reset-Result

        Update-Counts

    }

})

$chooseBackup.Add_Click({

    $picked = Show-PathPicker 'Choose Backup ZIP' $script:backup 'file'

    if ($picked) {

        $script:backup = $picked

        $backupLabel.Text = Split-Path -Leaf $script:backup

        $pathsTip.SetToolTip($backupLabel, $script:backup)

        if ($script:project) { Show-Step 1 }

        $script:plan = $null

        $script:result = $null

        $table.Rows.Clear()

        $summary.Text = 'Backup changed. Scan again before recovery.'

        Reset-Result

        Update-Counts

    }

})

$scanButton.Add_Click({

    if (-not $script:project) {

        Show-ThemedDialog 'AgentRescue' 'Choose a project first. A ZIP backup is optional for the project health scan.' | Out-Null

        return

    }

    try {

        $form.Cursor = 'WaitCursor'

        $health = Invoke-Health

        $script:plan = $null

        $script:result = $null

        Reset-Result

        $table.Rows.Clear()

        $eligible = 0

        if ($script:backup) {

            $script:plan = Invoke-Engine @('preview', '--project', $script:project, '--zip', $script:backup)

            $planIndex = 0

            foreach ($entry in $script:plan.entries) {

                $index = $table.Rows.Add($entry.status, $entry.source, $entry.destination)

                $table.Rows[$index].Tag = $planIndex

                if ($entry.recoverable) { $eligible++ }

                else { $table.Rows[$index].DefaultCellStyle.ForeColor = $muted }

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

        Update-Counts

        Show-Step 2

    } catch {

        $script:plan = $null

        $table.Rows.Clear()

        Reset-Result

        Update-Counts

        $summary.Text = 'Scan failed. No recovery plan is active.'

        $approveButton.Enabled = $false

        Show-ThemedDialog 'Scan failed' $_.Exception.Message | Out-Null

    } finally { $form.Cursor = 'Default' }

})

$approveButton.Add_Click({

    try { $selected = @(Get-SelectedSources $table $script:plan) }

    catch {

        Show-ThemedDialog 'AgentRescue' $_.Exception.Message | Out-Null

        return

    }

    if ($selected.Count -eq 0) {

        Show-ThemedDialog 'AgentRescue' 'Select at least one verified file.' | Out-Null

        return

    }

    $answer = Show-ThemedDialog 'Approve recovery' "Recover $($selected.Count) selected file(s) into a new folder? The source project will not be overwritten." -confirm

    if ($answer -ne 'Yes') { return }

    $picked = Show-PathPicker 'Choose Output Parent Folder' $script:outputParent 'directory'

    if (-not $picked) { return }

    $script:outputParent = $picked

    $folderName = 'AgentRescue-recovered-' + (Get-Date -Format 'yyyyMMdd-HHmmss')

    $output = Join-Path $script:outputParent $folderName

    Reset-Result

    try {

        $form.Cursor = 'WaitCursor'

        $invokeArgs = @('-B', $script:engine, 'recover', '--project', $script:project, '--zip', $script:backup,

                        '--output', $output, '--expected-sha256', $script:plan.archive_sha256)

        if ($shareBox.Checked) { $invokeArgs += '--shareable-status' }

        foreach ($name in $selected) { $invokeArgs += @('--select', $name) }

        # Windows PowerShell wraps native stderr in ErrorRecord objects.

        # Keep the CLI exit code and read the private result from stdout only.

        $processResult = & {

            $ErrorActionPreference = 'Continue'

            $lines = @(& python @invokeArgs 2>&1)

            [pscustomobject]@{ ExitCode = $LASTEXITCODE; Lines = $lines }

        }

        $exitCode = $processResult.ExitCode

        $stdout = ($processResult.Lines | Where-Object { $_ -is [string] }) -join [Environment]::NewLine

        if (-not $stdout.Trim()) { throw (($processResult.Lines | Out-String).Trim()) }

        $run = $stdout | ConvertFrom-Json

        if ($exitCode -notin @(0, 2) -or $run.outcome -notin @('completed','partial','failed') -or

            $run.output -ine $output -or -not $run.handoff) { throw 'The recovery result could not be verified.' }

        Show-RecoveryResult $run

    } catch {

        $resultLabel.Text = 'Recovery stopped before a result was available.'

        $resultLabel.ForeColor = $red

        Show-ThemedDialog 'Recovery failed' $_.Exception.Message | Out-Null

    } finally { $form.Cursor = 'Default' }

})

$openButton.Add_Click({

    if ($script:result) { Start-Process -FilePath 'explorer.exe' -ArgumentList ('"' + $script:result.output + '"') }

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

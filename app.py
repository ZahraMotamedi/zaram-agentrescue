"""Small offline Windows desktop interface for ZIP recovery."""
import os
from pathlib import Path
import subprocess
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import restore
import recovery


class AgentRescueApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AgentRescue · Local Recovery")
        self.geometry("860x620")
        self.minsize(720, 500)
        self.project = None
        self.archive = None
        self.plan = None
        self.eligible = {}
        self.result = None
        self._ui()

    def _ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"), foreground="#142a43")
        style.configure("Step.TLabel", font=("Segoe UI", 10, "bold"), foreground="#167c80")
        style.configure("TButton", padding=(12, 8))
        body = ttk.Frame(self, padding=24)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="AgentRescue", style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text="Local recovery · source files stay untouched", foreground="#526477").pack(anchor="w", pady=(2, 18))
        self.status = ttk.Label(body, text="1  Select Project", style="Step.TLabel")
        self.status.pack(anchor="w")
        row = ttk.Frame(body)
        row.pack(fill="x", pady=8)
        self.project_label = ttk.Label(row, text="Project: not selected")
        self.project_label.pack(anchor="w")
        ttk.Button(row, text="Choose Project", command=self.choose_project).pack(side="left", pady=6)
        ttk.Button(row, text="Choose Backup ZIP", command=self.choose_archive).pack(side="left", padx=8)
        ttk.Button(row, text="2  Scan & Preview", command=self.scan).pack(side="left")
        self.archive_label = ttk.Label(body, text="Backup: not selected")
        self.archive_label.pack(anchor="w", pady=(0, 10))
        ttk.Label(body, text="3  Review & Approve", style="Step.TLabel").pack(anchor="w")
        self.listbox = ttk.Frame(body)
        self.listbox.pack(fill="both", expand=True, pady=8)
        self.review = ttk.Treeview(self.listbox, columns=("status", "source", "destination"),
                                   show="headings", selectmode="extended")
        for column, title, width in (("status", "Status", 150), ("source", "Backup file", 260),
                                     ("destination", "Project path for comparison", 350)):
            self.review.heading(column, text=title)
            self.review.column(column, width=width, stretch=True)
        scroll = ttk.Scrollbar(self.listbox, orient="vertical", command=self.review.yview)
        self.review.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.review.pack(side="left", fill="both", expand=True)
        self.review.bind("<<TreeviewSelect>>", self._keep_eligible_selection)
        self.scan_summary = ttk.Label(body, text="Select verified files from the table. Use Ctrl or Shift for multiple files.", wraplength=800)
        self.scan_summary.pack(anchor="w")
        self.approve = ttk.Button(body, text="Approve selected files and Recover", command=self.run_recovery, state="disabled")
        self.approve.pack(anchor="w", pady=6)
        ttk.Label(body, text="4  Recover & Verify", style="Step.TLabel").pack(anchor="w", pady=(8, 0))
        self.result_label = ttk.Label(body, text="No files have been recovered.", wraplength=800)
        self.result_label.pack(anchor="w", pady=8)
        self.open_button = ttk.Button(body, text="Open Recovery Folder", command=self.open_folder, state="disabled")
        self.open_button.pack(anchor="w")

    def choose_project(self):
        picked = filedialog.askdirectory(title="Select project folder")
        if picked:
            self.project = Path(picked)
            self.project_label.config(text=f"Project: {self.project}")

    def choose_archive(self):
        picked = filedialog.askopenfilename(title="Select authorized backup", filetypes=[("ZIP backup", "*.zip")])
        if picked:
            self.archive = Path(picked)
            self.archive_label.config(text=f"Backup: {self.archive}")

    def scan(self):
        if not self.project or not self.archive:
            messagebox.showinfo("Select inputs", "Choose a project folder and an authorized backup ZIP first.")
            return
        try:
            self.plan = restore.preview(self.archive, self.project)
            archive_status = recovery.zip_file(self.archive)["status"]
            self.review.delete(*self.review.get_children())
            self.eligible.clear()
            for index, entry in enumerate(self.plan["entries"]):
                item_id = str(index)
                self.review.insert("", "end", iid=item_id,
                                   values=(entry["status"], entry["source"], entry.get("destination") or ""))
                if entry.get("recoverable"):
                    self.eligible[item_id] = entry["source"]
            self.scan_summary.config(text=f"Backup: {self.archive.name} · overall ZIP status: {archive_status} · "
                                          f"{len(self.eligible)} verified file(s) eligible. Select rows to recover. "
                                          "Damaged entries remain unavailable.")
            self.status.config(text="2  Scan complete · 3  Review & Approve")
            self.approve.config(state="normal" if any(r.get("recoverable") for r in self.plan["entries"]) else "disabled")
        except Exception as error:
            self.plan = None
            self.eligible.clear()
            self.approve.config(state="disabled")
            messagebox.showerror("Scan failed", str(error))

    def _keep_eligible_selection(self, _event):
        selected = self.review.selection()
        allowed = [item for item in selected if item in self.eligible]
        if len(allowed) != len(selected):
            self.review.selection_set(*allowed)

    def run_recovery(self):
        choices = [self.eligible[item] for item in self.review.selection() if item in self.eligible]
        if not choices:
            messagebox.showinfo("Select files", "Select at least one recoverable file to continue.")
            return
        if not messagebox.askyesno("Approve recovery", f"Recover {len(choices)} selected file(s) into a new folder?\nThe project source will not be overwritten."):
            return
        output = filedialog.asksaveasfilename(title="Choose a new recovery folder name", initialfile="AgentRescue-recovered",
                                               defaultextension="", filetypes=[("Folder name", "*")])
        if not output:
            return
        try:
            self.result = restore.recover(self.plan, choices, Path(output))
            if self.result["outcome"] != "completed" or self.result["source_project_unchanged"] is not True:
                self.status.config(text="4  Recovery needs review")
                self.result_label.config(text=f"Output: {self.result['output']} | Private HANDOFF: {self.result['handoff']}")
                self.open_button.config(state="normal")
                messagebox.showwarning("Recovery needs review", "Inspect RECOVERY-HANDOFF.md before using the isolated output.")
                return
            self.status.config(text="4  Recovery complete · SHA-256 verified")
            self.result_label.config(text=f"Recovered to: {self.result['output']} · {len(self.result['files'])} file(s) verified · HANDOFF: {self.result['handoff']}")
            self.open_button.config(state="normal")
            messagebox.showinfo("Recovery verified", f"Output folder:\n{self.result['output']}\n\nSHA-256 verified for restored files and source project. RECOVERY-HANDOFF.md is ready for the next agent.")
        except Exception as error:
            messagebox.showerror("Recovery failed", str(error))

    def open_folder(self):
        if self.result:
            os.startfile(self.result["output"])


if __name__ == "__main__":
    if os.name == "nt":
        subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File",
                        str(Path(__file__).with_name("app.ps1"))], check=True)
    else:
        AgentRescueApp().mainloop()

from pathlib import Path
import sys

project = Path(sys.argv[1])
path = project / "opsmaster" / "ui.py"
source = path.read_text(encoding="utf-8")
replacements = [
    ("import os,shlex,stat,datetime,base64", "import os,posixpath,shlex,stat,datetime,base64"),
    ("super().__init__();self.db=Store();self.current=None;self.command_task=None;self.shell=None;self.monitor=None",
     "super().__init__();self.db=Store();self.current=None;self.command_task=None;self.shell=None;self.monitor=None;self._shutdown_pending=False"),
    ('''        def op(sf):
            items=sf.listdir_attr(path);items.sort(key=lambda a:(not stat.S_ISDIR(a.st_mode),a.filename.lower()));self.sftp_table.setRowCount(len(items))
            for i,a in enumerate(items):
                vals=[a.filename,"目录" if stat.S_ISDIR(a.st_mode) else "文件",str(a.st_size),datetime.datetime.fromtimestamp(a.st_mtime).strftime("%Y-%m-%d %H:%M")]
                for j,v in enumerate(vals):self.sftp_table.setItem(i,j,QTableWidgetItem(v))''',
     '''        def op(sf):
            items=sf.listdir_attr(path);items.sort(key=lambda a:(not stat.S_ISDIR(a.st_mode),a.filename.lower()))
            self.sftp_table.setRowCount(len(items)+(1 if posixpath.normpath(path)!="/" else 0))
            offset=0
            if posixpath.normpath(path)!="/":
                for j,v in enumerate(["..","上级目录","—","—"]):self.sftp_table.setItem(0,j,QTableWidgetItem(v))
                offset=1
            for i,a in enumerate(items,offset):
                vals=[a.filename,"目录" if stat.S_ISDIR(a.st_mode) else "文件",str(a.st_size),datetime.datetime.fromtimestamp(a.st_mtime).strftime("%Y-%m-%d %H:%M")]
                for j,v in enumerate(vals):self.sftp_table.setItem(i,j,QTableWidgetItem(v))
            self.sftp_status.setText(f"{path} · {len(items)} 个项目")'''),
    ('''        if typ=="目录":
            p=self.remote_path.text().rstrip("/")+"/"+name;self.remote_path.setText(os.path.normpath(p));self.sftp_list()''',
     '''        if name=="..":
            self.remote_path.setText(posixpath.dirname(posixpath.normpath(self.remote_path.text())) or "/");self.sftp_list()
        elif typ=="目录":
            p=posixpath.join(self.remote_path.text().rstrip("/") or "/",name);self.remote_path.setText(posixpath.normpath(p));self.sftp_list()'''),
    ('if f:self.with_sftp(lambda sf:sf.put(f,self.remote_path.text().rstrip("/")+"/"+os.path.basename(f)));self.sftp_list()',
     'if f:self.with_sftp(lambda sf:sf.put(f,posixpath.join(self.remote_path.text().rstrip("/") or "/",os.path.basename(f))));self.sftp_list()'),
    ('if target:self.with_sftp(lambda sf:sf.get(self.remote_path.text().rstrip("/")+"/"+name,target))',
     'if target:self.with_sftp(lambda sf:sf.get(posixpath.join(self.remote_path.text().rstrip("/") or "/",name),target))'),
    ('''        if QMessageBox.question(self,"删除远程文件",f"确认删除 {name}？")==QMessageBox.Yes:
            self.with_sftp(lambda sf:sf.remove(self.remote_path.text().rstrip("/")+"/"+name));self.sftp_list()''',
     '''        typ=self.sftp_table.item(r,1).text()
        if typ=="上级目录":return
        if QMessageBox.question(self,"删除远程项目",f"确认删除 {name}？\\n目录必须为空才能删除。")==QMessageBox.Yes:
            remote=posixpath.join(self.remote_path.text().rstrip("/") or "/",name)
            self.with_sftp(lambda sf:sf.rmdir(remote) if typ=="目录" else sf.remove(remote));self.sftp_list()'''),
    ('''    def closeEvent(self,event):
        self.stop_shell()
        if self.monitor and self.monitor.isRunning():self.monitor.wait(2000)
        event.accept()''',
     '''    def _try_finish_close(self):
        workers=[self.monitor,self.command_task,self.shell]
        if not any(worker and worker.isRunning() for worker in workers):
            self.shell=None
            self.close()

    def closeEvent(self,event):
        if self.shell:self.shell.stop()
        workers=[self.monitor,self.command_task,self.shell]
        running=[worker for worker in workers if worker and worker.isRunning()]
        if running:
            event.ignore()
            if not self._shutdown_pending:
                self._shutdown_pending=True
                self.setEnabled(False)
                for worker in running:worker.finished.connect(self._try_finish_close)
            return
        event.accept()'''),
]
for old, new in replacements:
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Expected exactly one match ({count}): {old[:80]!r}")
    source = source.replace(old, new, 1)
path.write_text(source, encoding="utf-8")

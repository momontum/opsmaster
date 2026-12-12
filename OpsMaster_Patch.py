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

# Repair the SSH credential workflow. Passwords belong in Windows Credential Manager,
# never in the private-key path field or SQLite.
source = source.replace(
    "from .ssh import SSHClient,get_password,set_password",
    "from .ssh import SSHClient,get_password,set_password,delete_password",
    1,
)
old_dialog = '''        self.user=QLineEdit("ops");self.auth=QComboBox();self.auth.addItems(["key","password"]);self.key=QLineEdit()
        self.group=QLineEdit("生产");self.notes=QLineEdit();self.mode=QComboBox();self.mode.addItems(["hybrid","ssh","agent"])
        self.metrics=QSpinBox();self.metrics.setRange(1,65535);self.metrics.setValue(9100)
        for label,x in [("显示名称",self.name),("主机/IP",self.host),("SSH端口",self.port),("SSH用户",self.user),("认证",self.auth),("私钥路径",self.key),("分组",self.group),("监控模式",self.mode),("Node Exporter端口",self.metrics),("备注",self.notes)]:f.addRow(label,x)'''
new_dialog = '''        self.user=QLineEdit("ops");self.auth=QComboBox();self.auth.addItems(["password","key"])
        self.key=QLineEdit();self.key.setPlaceholderText("例如 C:/Users/用户名/.ssh/id_ed25519")
        self.password=QLineEdit();self.password.setEchoMode(QLineEdit.Password);self.password.setPlaceholderText("输入 Linux SSH 登录密码")
        self.key_label=QLabel("私钥路径");self.password_label=QLabel("SSH 密码")
        self.group=QLineEdit("生产");self.notes=QLineEdit();self.mode=QComboBox();self.mode.addItems(["hybrid","ssh","agent"])
        self.metrics=QSpinBox();self.metrics.setRange(1,65535);self.metrics.setValue(9100)
        for label,x in [("显示名称",self.name),("主机/IP",self.host),("SSH端口",self.port),("SSH用户",self.user),("认证",self.auth)]:
            f.addRow(label,x)
        f.addRow(self.password_label,self.password);f.addRow(self.key_label,self.key)
        for label,x in [("分组",self.group),("监控模式",self.mode),("Node Exporter端口",self.metrics),("备注",self.notes)]:f.addRow(label,x)
        self.auth.currentTextChanged.connect(self.update_auth_fields)'''
if source.count(old_dialog) != 1:
    raise SystemExit("ServerDialog controls anchor mismatch")
source=source.replace(old_dialog,new_dialog,1)
old_row='''            self.notes.setText(row.get("notes") or "");self.mode.setCurrentText(row.get("monitor_mode","hybrid"));self.metrics.setValue(row.get("metrics_port") or 9100)
    def data(self):'''
new_row='''            self.notes.setText(row.get("notes") or "");self.mode.setCurrentText(row.get("monitor_mode","hybrid"));self.metrics.setValue(row.get("metrics_port") or 9100)
            if row.get("auth")=="password":
                self.password.setPlaceholderText("留空保留现有密码；如需更换请重新输入")
        self.update_auth_fields(self.auth.currentText())
    def update_auth_fields(self, auth):
        is_password = auth == "password"
        self.password_label.setVisible(is_password);self.password.setVisible(is_password)
        self.key_label.setVisible(not is_password);self.key.setVisible(not is_password)
    def data(self):'''
if source.count(old_row) != 1:
    raise SystemExit("ServerDialog row anchor mismatch")
source=source.replace(old_row,new_row,1)
# Replace add/edit/test handlers together, so a saved password is tied to the exact
# username/host/port credential key consumed by every SSH worker.
start='''    def add_asset(self):
        d=ServerDialog(self)
        if d.exec()==QDialog.Accepted:
            data=d.data()
            if not data[0] or not data[1] or not data[3]:return QMessageBox.warning(self,"校验","名称、主机和用户必填")
            self.db.add_server(data);self.refresh_assets()
            if data[4]=="password":
                p,ok=QInputDialog.getText(self,"SSH 凭据","输入密码（存入 Windows 凭据管理器）",QLineEdit.Password)
                if ok and p:
                    try:set_password(dict(zip(["name","host","port","username","auth","keyfile","group_name","notes","monitor_mode","metrics_port"],data)),p)
                    except Exception as e:QMessageBox.warning(self,"凭据错误",str(e))
    def edit_asset(self):
        s=self.selected_asset()
        if not s:return
        d=ServerDialog(self,s)
        if d.exec()==QDialog.Accepted:self.db.update_server(s["id"],d.data());self.refresh_assets()
    def delete_asset(self):
        s=self.selected_asset()
        if s and QMessageBox.question(self,"删除",f"确认删除资产 {s['name']}？")==QMessageBox.Yes:self.db.delete_server(s["id"]);self.refresh_assets()
    def test_asset(self):
        s=self.selected_asset()
        if s:self.task(s,"hostname && id",lambda r,e:QMessageBox.information(self,"SSH 测试",e if e else r["output"]))'''
end='''    def _save_asset_password(self, data, password):
        if data[4] != "password":
            return
        if not password:
            raise ValueError("密码认证必须填写 SSH 登录密码")
        server=dict(zip(["name","host","port","username","auth","keyfile","group_name","notes","monitor_mode","metrics_port"],data))
        set_password(server,password)
    def add_asset(self):
        d=ServerDialog(self)
        if d.exec()!=QDialog.Accepted:return
        data=d.data()
        if not data[0] or not data[1] or not data[3]:
            return QMessageBox.warning(self,"校验","名称、主机和用户必填")
        try:
            if data[4]=="password":self._save_asset_password(data,d.password.text())
            self.db.add_server(data);self.refresh_assets()
        except Exception as e:
            QMessageBox.critical(self,"保存失败",f"服务器未保存：{e}")
    def edit_asset(self):
        s=self.selected_asset()
        if not s:return
        d=ServerDialog(self,s)
        if d.exec()!=QDialog.Accepted:return
        data=d.data()
        try:
            if data[4]=="password" and d.password.text():
                self._save_asset_password(data,d.password.text())
            elif data[4]=="password":
                # Keep the previous secret only when the credential identity is unchanged.
                same=(data[1]==s["host"] and data[2]==s["port"] and data[3]==s["username"])
                if not same or not get_password(s):
                    return QMessageBox.warning(self,"缺少密码","主机、端口或用户已变化，请输入新的 SSH 密码后重新保存")
            self.db.update_server(s["id"],data);self.refresh_assets()
        except Exception as e:QMessageBox.critical(self,"保存失败",str(e))
    def delete_asset(self):
        s=self.selected_asset()
        if s and QMessageBox.question(self,"删除",f"确认删除资产 {s['name']}？")==QMessageBox.Yes:
            delete_password(s);self.db.delete_server(s["id"]);self.refresh_assets()
    def ensure_password(self,s):
        if s.get("auth")!="password":return True
        password=get_password(s)
        if password:return True
        password,ok=QInputDialog.getText(self,"SSH 登录密码",f"请输入 {s['username']}@{s['host']} 的 SSH 密码",QLineEdit.Password)
        if not ok or not password:return False
        try:set_password(s,password);return True
        except Exception as e:
            QMessageBox.critical(self,"凭据保存失败",str(e));return False
    def test_asset(self):
        s=self.selected_asset()
        if not s:return
        if not self.ensure_password(s):return
        self.task(s,"hostname && id",lambda r,e:QMessageBox.information(self,"SSH 测试",e if e else r["output"]))'''
if source.count(start) != 1:
    raise SystemExit("asset handler anchor mismatch")
source=source.replace(start,end,1)
# Ensure terminal and SFTP can recover older records created without a stored password.
source=source.replace('''        self.stop_shell();self.shell=InteractiveShell(s);''','''        if not self.ensure_password(s):return
        self.stop_shell();self.shell=InteractiveShell(s);''',1)
source=source.replace('''        if not s:return
        c=None
        try:c=SSHClient(s).connect(get_password(s));''','''        if not s:return
        if not self.ensure_password(s):return
        c=None
        try:c=SSHClient(s).connect(get_password(s));''',1)


# Harden SSH TCP/banner negotiation and provide actionable diagnostics.
ssh_path = project / "opsmaster" / "ssh.py"
ssh_source = ssh_path.read_text(encoding="utf-8")
if "import os, paramiko, keyring" not in ssh_source:
    raise SystemExit("SSH import anchor mismatch")
ssh_source = ssh_source.replace(
    "import os, paramiko, keyring",
    "import os, socket, paramiko, keyring",
    1,
)
timeout_anchor = "timeout=timeout,banner_timeout=timeout,auth_timeout=timeout,"
if ssh_source.count(timeout_anchor) != 1:
    raise SystemExit("SSH timeout anchor mismatch")
ssh_source = ssh_source.replace(
    timeout_anchor,
    "timeout=timeout,banner_timeout=max(timeout,30),auth_timeout=max(timeout,30),",
    1,
)
connect_anchor = "        self.client.connect(**kw)\n        return self"
connect_replacement = """        sock=None
        try:
            # Separate TCP reachability from SSH protocol negotiation so that
            # firewalls, port-forwarding mistakes and non-SSH services are clearer.
            sock=socket.create_connection((s["host"],int(s.get("port",22))),timeout=timeout)
            self.client.connect(sock=sock,**kw)
        except socket.timeout as exc:
            if sock:sock.close()
            raise TimeoutError(f"连接 {s['host']}:{s.get('port',22)} 超时：请检查网络、安全组和端口转发") from exc
        except paramiko.SSHException as exc:
            if sock and not self.client.get_transport():sock.close()
            message=str(exc)
            if "Error reading SSH protocol banner" in message or "banner" in message.lower():
                raise ConnectionError(
                    f"已连接到 {s['host']}:{s.get('port',22)}，但 30 秒内未收到 SSH 协议 Banner。"
                    "请确认该端口运行的是 sshd，而不是 Web/代理服务；并检查云安全组、防火墙、端口转发及 sshd 状态。"
                ) from exc
            raise
        except Exception:
            if sock and not self.client.get_transport():sock.close()
            raise
        return self"""
if ssh_source.count(connect_anchor) != 1:
    raise SystemExit("SSH connect anchor mismatch")
ssh_source=ssh_source.replace(connect_anchor,connect_replacement,1)
ssh_path.write_text(ssh_source,encoding="utf-8")

path.write_text(source, encoding="utf-8")

# Build diagnostics: capture monitoring and worker source in Actions logs.


# OpsMaster 2.3 monitoring fallback and dashboard diagnostics.
monitor_path = project / "opsmaster" / "monitoring.py"
monitor_source = monitor_path.read_text(encoding="utf-8")
old_collect = '''        if mode in ("hybrid", "agent"):
            try:
                metrics = node_exporter_metrics(server)
                return server["id"], server["name"], metrics, None
            except Exception as exc:
                if mode == "agent":
                    return server["id"], server["name"], None, f"Agent 不可用：{exc}"
        try:
            return server["id"], server["name"], ssh_metrics(server), None
        except Exception as exc:
            return server["id"], server["name"], None, str(exc)'''
new_collect = '''        node_error = None
        if mode in ("hybrid", "agent"):
            try:
                metrics = node_exporter_metrics(server)
                return server["id"], server["name"], metrics, None
            except Exception as exc:
                node_error = f"Node Exporter {server.get('host')}:{server.get('metrics_port') or 9100} 不可用：{type(exc).__name__}: {exc}"
                if mode == "agent":
                    return server["id"], server["name"], None, node_error
        try:
            metrics = ssh_metrics(server)
            metrics["source"] = "ssh_fallback" if node_error else "ssh"
            return server["id"], server["name"], metrics, None
        except Exception as exc:
            ssh_error = f"SSH 采集失败：{type(exc).__name__}: {exc}"
            detail = f"{node_error}；{ssh_error}" if node_error else ssh_error
            return server["id"], server["name"], None, detail'''
if monitor_source.count(old_collect) != 1:
    raise SystemExit("FleetMonitor.collect_one anchor mismatch")
monitor_path.write_text(monitor_source.replace(old_collect, new_collect, 1), encoding="utf-8")

ui_source = path.read_text(encoding="utf-8")
old_init = "super().__init__();self.db=Store();self.current=None;self.command_task=None;self.shell=None;self.monitor=None;self._shutdown_pending=False"
new_init = "super().__init__();self.db=Store();self.current=None;self.command_task=None;self.shell=None;self.monitor=None;self._shutdown_pending=False;self._monitor_state={}"
if ui_source.count(old_init) != 1:
    raise SystemExit("MainWindow init diagnostics anchor mismatch")
ui_source = ui_source.replace(old_init, new_init, 1)

old_metrics = '''        for sid,name,m,err in results:
            if m:
                online+=1;self.db.save_metrics(sid,m)
                cpu=m.get("cpu",0) or 0;mem=m.get("memory",0) or 0;disk=m.get("disk",0) or 0
                if cpu>85 or mem>90 or disk>85:alerts+=1'''
new_metrics = '''        for sid,name,m,err in results:
            if m:
                self._monitor_state[sid]={"status":"在线","error":"","source":m.get("source","—")}
                online+=1;self.db.save_metrics(sid,m)
                cpu=m.get("cpu",0) or 0;mem=m.get("memory",0) or 0;disk=m.get("disk",0) or 0
                if cpu>85 or mem>90 or disk>85:alerts+=1
            else:
                self._monitor_state[sid]={"status":"采集失败","error":err or "未返回错误详情","source":"—"}'''
if ui_source.count(old_metrics) != 1:
    raise SystemExit("metrics_ready state anchor mismatch")
ui_source=ui_source.replace(old_metrics,new_metrics,1)

old_status = '''        self.statusBar().showMessage(f"采集完成：在线 {online}/{len(results)} · 告警 {alerts}")'''
new_status = '''        self.refresh_dashboard()
        self.statusBar().showMessage(f"采集完成：在线 {online}/{len(results)} · 失败 {len(results)-online} · 告警 {alerts}")'''
if ui_source.count(old_status) != 1:
    raise SystemExit("metrics_ready completion anchor mismatch")
ui_source=ui_source.replace(old_status,new_status,1)

old_dash = '''            else:
                vals=[s["name"],"等待采集","—","—","—","—","—"]
            for j,v in enumerate(vals):self.overview.setItem(i,j,QTableWidgetItem(str(v)))'''
new_dash = '''            else:
                state=self._monitor_state.get(s["id"],{})
                status=state.get("status","等待采集")
                error=state.get("error","")
                vals=[s["name"],(status+"："+error[:90]) if error else status,"—","—","—","—",state.get("source","—")]
            for j,v in enumerate(vals):self.overview.setItem(i,j,QTableWidgetItem(str(v)))'''
if ui_source.count(old_dash) != 1:
    raise SystemExit("dashboard error display anchor mismatch")
ui_source=ui_source.replace(old_dash,new_dash,1)
path.write_text(ui_source,encoding="utf-8")


# OpsMaster 2.4: fix SSH metric framing and tolerate adjacent tagged fields.
monitor_path = project / "opsmaster" / "monitoring.py"
monitor_source = monitor_path.read_text(encoding="utf-8")
old_mem_command = """printf 'MEM|'; free -m | awk '/Mem:/{if($2>0)printf "%.1f",$3/$2*100;else print 0}'"""
new_mem_command = """printf 'MEM|'; free -m | awk '/Mem:/{if($2>0)printf "%.1f",$3/$2*100;else printf "0"}'; printf '\\n'"""
if monitor_source.count(old_mem_command) != 1:
    raise SystemExit("SSH MEM command anchor mismatch")
monitor_source = monitor_source.replace(old_mem_command, new_mem_command, 1)

old_parser = """    data = {}
    for line in output.splitlines():
        if "|" in line:
            key, value = line.split("|", 1)
            data[key] = value.strip()
    return {
        "source": "ssh", "host": data.get("HOST", ""), "uptime": data.get("UP", ""),
        "cpu": float(data.get("CPU", 0) or 0), "memory": float(data.get("MEM", 0) or 0),
        "disk": float(data.get("DISK", 0) or 0), "load1": float(data.get("LOAD", 0) or 0),
        "net": data.get("NET", ""),
    }"""
new_parser = """    # Parse tag boundaries rather than relying only on newlines. Some remote
    # awk implementations use printf without a trailing newline, causing
    # adjacent fields such as 'MEM|13.7DISK|8' to arrive on one line.
    data = {}
    chunks = re.split(r"(?=(?:HOST|UP|CPU|MEM|DISK|LOAD|NET)\\|)", output)
    for chunk in chunks:
        chunk = chunk.strip()
        if "|" not in chunk:
            continue
        key, value = chunk.split("|", 1)
        key = key.strip()
        if key in {"HOST", "UP", "CPU", "MEM", "DISK", "LOAD", "NET"}:
            data[key] = value.strip()

    def number(key: str) -> float:
        raw = data.get(key, "0").strip()
        match = re.match(r"^[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][-+]?\\d+)?", raw)
        if not match:
            raise ValueError(f"SSH 监控字段 {key} 不是有效数字：{raw!r}")
        return float(match.group(0))

    return {
        "source": "ssh", "host": data.get("HOST", ""), "uptime": data.get("UP", ""),
        "cpu": number("CPU"), "memory": number("MEM"),
        "disk": number("DISK"), "load1": number("LOAD"),
        "net": data.get("NET", ""),
    }"""
monitor_path.write_text(monitor_source, encoding="utf-8")


# ===== OpsMaster 2.5 feature set =====
ui_path = project / "opsmaster" / "ui.py"
ui = ui_path.read_text(encoding="utf-8")
ui = ui.replace("from PySide6.QtCore import Qt,QTimer","from PySide6.QtCore import Qt,QTimer,QSettings,QUrl",1)
ui = ui.replace("from PySide6.QtWidgets import *","from PySide6.QtWidgets import *\nfrom PySide6.QtGui import QPainter,QPen,QColor,QFont,QDesktopServices",1)
ui = ui.replace("import os,posixpath,shlex,stat,datetime,base64","import os,posixpath,shlex,stat,datetime,base64,sqlite3,csv,time,socket",1)
if "sqlite3,csv,time,socket" not in ui:
    ui = ui.replace("import os,shlex,stat,datetime,base64","import os,shlex,stat,datetime,base64,sqlite3,csv,time,socket",1)

ui += r'''

class MetricHistory:
    def __init__(self):
        root=os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"),".local","share")
        self.directory=os.path.join(root,"OpsMaster");os.makedirs(self.directory,exist_ok=True)
        self.path=os.path.join(self.directory,"metrics_history.db")
        with sqlite3.connect(self.path) as c:
            c.execute("""CREATE TABLE IF NOT EXISTS metrics(
                id INTEGER PRIMARY KEY, server_id INTEGER NOT NULL, ts REAL NOT NULL,
                cpu REAL,memory REAL,disk REAL,load1 REAL,latency_ms REAL,source TEXT)""")
            c.execute("CREATE INDEX IF NOT EXISTS idx_metrics_server_ts ON metrics(server_id,ts)")
            c.commit()
    def add(self,sid,m,days=30):
        vals=[]
        for k in ("cpu","memory","disk","load1","latency_ms"):
            try: vals.append(float(m[k]) if m.get(k) is not None else None)
            except (TypeError,ValueError): vals.append(None)
        with sqlite3.connect(self.path,timeout=15) as c:
            c.execute("INSERT INTO metrics(server_id,ts,cpu,memory,disk,load1,latency_ms,source) VALUES(?,?,?,?,?,?,?,?)",
                (int(sid),time.time(),*vals,str(m.get("source") or "")))
            c.execute("DELETE FROM metrics WHERE ts<?",(time.time()-max(1,int(days))*86400,))
            c.commit()
    def query(self,sid,metric,since):
        if metric not in {"cpu","memory","disk","load1","latency_ms"}:return []
        with sqlite3.connect(self.path,timeout=15) as c:
            return c.execute(f"SELECT ts,{metric} FROM metrics WHERE server_id=? AND ts>=? AND {metric} IS NOT NULL ORDER BY ts",(int(sid),float(since))).fetchall()
    def purge(self,days):
        with sqlite3.connect(self.path,timeout=15) as c:
            cur=c.execute("DELETE FROM metrics WHERE ts<?",(time.time()-max(1,int(days))*86400,));c.commit();return cur.rowcount
    def export_csv(self,path):
        with sqlite3.connect(self.path,timeout=15) as c:
            rows=c.execute("SELECT server_id,datetime(ts,'unixepoch','localtime'),cpu,memory,disk,load1,latency_ms,source FROM metrics ORDER BY ts").fetchall()
        with open(path,"w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f);w.writerow(["服务器ID","采集时间","CPU%","内存%","磁盘%","Load1","TCP延迟ms","来源"]);w.writerows(rows)
        return len(rows)

class MetricChart(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent);self.setMinimumHeight(290);self.points=[];self.title="监控趋势"
    def set_data(self,points,title):
        self.points=points;self.title=title;self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing);p.fillRect(self.rect(),QColor("#101b29"))
        left,right,top,bottom=60,20,42,38;pw=max(1,self.width()-left-right);ph=max(1,self.height()-top-bottom)
        p.setPen(QColor("#e5edf6"));p.setFont(QFont("Microsoft YaHei UI",10,QFont.Bold));p.drawText(18,25,self.title)
        vals=[float(v) for _,v in self.points if v is not None]
        if not vals:
            p.setPen(QColor("#91a8bf"));p.drawText(self.rect(),Qt.AlignCenter,"暂无历史数据，请等待采集或调整时间范围");return
        lo=min(0.0,min(vals));hi=max(vals);hi=hi if hi>lo else lo+1;hi+=(hi-lo)*.12
        lo=max(0,lo-(hi-lo)*.05)
        for i in range(5):
            y=top+int(ph*i/4);p.setPen(QColor("#2b3d52"));p.drawLine(left,y,left+pw,y)
            p.setPen(QColor("#91a8bf"));p.drawText(5,y+4,48,16,Qt.AlignRight,f"{hi-(hi-lo)*i/4:.1f}")
        ts=[float(t) for t,_ in self.points];t0=min(ts);t1=max(ts) if max(ts)>min(ts) else min(ts)+1
        from PySide6.QtCore import QPointF
        p.setPen(QPen(QColor("#62d7c6"),2));prev=None
        for t,v in self.points:
            x=left+(float(t)-t0)/(t1-t0)*pw;y=top+(hi-float(v))/(hi-lo)*ph
            pt=QPointF(x,y)
            if prev is not None:p.drawLine(prev,pt)
            p.drawEllipse(pt,2.5,2.5);prev=pt
        p.setPen(QColor("#91a8bf"));p.drawText(left,self.height()-9,pw,16,Qt.AlignLeft,datetime.datetime.fromtimestamp(t0).strftime("%m-%d %H:%M"))
        p.drawText(left,self.height()-9,pw,16,Qt.AlignRight,datetime.datetime.fromtimestamp(t1).strftime("%m-%d %H:%M"))

'''

# History store is deliberately separate from the existing asset database.
if ui.count("self.db=Store();") != 1: raise SystemExit("2.5 store init anchor mismatch")
ui=ui.replace("self.db=Store();","self.db=Store();self.history=MetricHistory();self.settings_store=QSettings('OpsMaster','OpsMaster');self._latest_metrics={};",1)
ui=ui.replace('self.setWindowTitle("OpsMaster 2.2 · Linux Fleet Operations")','self.setWindowTitle("OpsMaster 2.5 · Linux Fleet Operations")',1)
ui=ui.replace('sl.addStretch();sl.addWidget(QLabel("v2.2.0 · Windows x64"))','sl.addStretch();sl.addWidget(QLabel("v2.5.0 · Windows x64"))',1)
ui=ui.replace("self.timer.start(15000)","self.timer.start(max(5,int(self.settings_store.value('monitor_interval_sec',15)))*1000)",1)
if ui.count("self.db.save_metrics(sid,m)") != 1: raise SystemExit("2.5 metric save anchor mismatch")
ui=ui.replace("self.db.save_metrics(sid,m)","self.db.save_metrics(sid,m)\n                self._latest_metrics[sid]=dict(m)\n                self.history.add(sid,m,int(self.settings_store.value('retention_days',30)))",1)
if ui.count("self.monitor=FleetMonitor(ss,12);") != 1: raise SystemExit("2.5 monitor worker anchor mismatch")
ui=ui.replace("self.monitor=FleetMonitor(ss,12);","self.monitor=FleetMonitor(ss,12);self.monitor.latency_timeout=int(self.settings_store.value('latency_timeout_sec',3));",1)

# Add TCP connect timing (milliseconds) to the existing Hybrid result.
mon_path=project/"opsmaster"/"monitoring.py";mon=mon_path.read_text(encoding="utf-8")
mon=mon.replace("import re\n","import re\nimport socket\nimport time\n",1)
mon += r'''
_original_collect_one_latency = FleetMonitor.collect_one
def _collect_one_latency(self,server):
    latency=None
    try:
        start=time.perf_counter()
        with socket.create_connection((server["host"],int(server.get("port",22))),timeout=max(1,int(getattr(self,"latency_timeout",3)))):
            latency=round((time.perf_counter()-start)*1000,1)
    except Exception:pass
    sid,name,metrics,error=_original_collect_one_latency(self,server)
    if metrics is not None:metrics["latency_ms"]=latency
    return sid,name,metrics,error
FleetMonitor.collect_one=_collect_one_latency
'''
mon_path.write_text(mon,encoding="utf-8")

# Rebuild dashboard with TCP latency column.
ui += r'''
def _dashboard25(self):
    w=QWidget();l=QVBoxLayout(w);grid=QGridLayout();l.addLayout(grid);self.kpi={}
    for i,(k,t) in enumerate([("all","资产总数"),("online","在线"),("offline","离线"),("alerts","告警")]):
        f,fl=card(t);v=QLabel("0");v.setStyleSheet("font-size:30px;color:#62d7c6;border:0");fl.addWidget(v);self.kpi[k]=v;grid.addWidget(f,0,i)
    f,fl=card("服务器资源概况","Hybrid 混合采集 · TCP 延迟检测 · 本地历史数据")
    self.overview=QTableWidget(0,8);self.overview.setHorizontalHeaderLabels(["服务器","状态","CPU %","内存 %","磁盘 %","Load 1m","TCP延迟 ms","采集方式"])
    self.overview.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);fl.addWidget(self.overview);l.addWidget(f)
    row=QHBoxLayout();row.addWidget(mkbtn("立即刷新",self.collect_metrics));row.addWidget(mkbtn("管理服务器",lambda:self.show_page("服务器资产")));row.addStretch();l.addLayout(row);return w

def _refresh_dashboard25(self):
    if not hasattr(self,"overview"):return
    ss=self.servers();self.kpi["all"].setText(str(len(ss)));self.overview.setRowCount(len(ss));online=alerts=0
    for i,s in enumerate(ss):
        m=self._latest_metrics.get(s["id"])
        if m is None:
            old=self.db.metric_history(s["id"],1);m=old[0] if old else None
        if m:
            online+=1;cpu=m.get("cpu");mem=m.get("memory");disk=m.get("disk");lat=m.get("latency_ms")
            if (cpu is not None and cpu>int(self.settings_store.value("cpu_alert",85))) or (mem is not None and mem>int(self.settings_store.value("memory_alert",90))) or (disk is not None and disk>int(self.settings_store.value("disk_alert",85))) or (lat is not None and lat>int(self.settings_store.value("latency_warning_ms",200))):alerts+=1
            lat_text="不可测" if lat is None else f"{lat:.1f}"+(" 偏高" if lat>int(self.settings_store.value("latency_warning_ms",200)) else "")
            vals=[s["name"],"在线",f"{cpu:.1f}" if cpu is not None else "—",f"{mem:.1f}" if mem is not None else "—",f"{disk:.1f}" if disk is not None else "—",str(m.get("load1","—")),lat_text,m.get("source","—")]
        else:vals=[s["name"],"等待采集","—","—","—","—","—","—"]
        for j,v in enumerate(vals):self.overview.setItem(i,j,QTableWidgetItem(str(v)))
    self.kpi["online"].setText(str(online));self.kpi["offline"].setText(str(len(ss)-online));self.kpi["alerts"].setText(str(alerts))

def _monitor_page25(self):
    w=QWidget();l=QVBoxLayout(w);bar=QHBoxLayout()
    self.monitor_server=QComboBox();bar.addWidget(QLabel("服务器"));bar.addWidget(self.monitor_server,2)
    self.chart_metric=QComboBox()
    for label,key in [("CPU 使用率","cpu"),("内存使用率","memory"),("磁盘使用率","disk"),("Load 1m","load1"),("TCP 延迟","latency_ms")]:self.chart_metric.addItem(label,key)
    bar.addWidget(QLabel("指标"));bar.addWidget(self.chart_metric,1)
    self.chart_range=QComboBox()
    for label,sec in [("1 小时",3600),("6 小时",21600),("24 小时",86400),("7 天",604800),("30 天",2592000)]:self.chart_range.addItem(label,sec)
    bar.addWidget(QLabel("范围"));bar.addWidget(self.chart_range,1)
    bar.addWidget(mkbtn("刷新采集",self.collect_metrics));bar.addWidget(mkbtn("刷新曲线",self.refresh_chart));l.addLayout(bar)
    self.metric_table=QTableWidget(0,8);self.metric_table.setHorizontalHeaderLabels(["服务器","状态","CPU %","内存 %","磁盘 %","Load 1m","TCP延迟 ms","来源"]);self.metric_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);l.addWidget(self.metric_table)
    self.metric_chart=MetricChart();l.addWidget(self.metric_chart,1)
    self.metric_detail=QLabel("曲线数据保存在本机 SQLite；保留期限可在「设置」中调整。");l.addWidget(self.metric_detail)
    self.fill_combos()
    self.monitor_server.currentIndexChanged.connect(self.refresh_chart);self.chart_metric.currentIndexChanged.connect(self.refresh_chart);self.chart_range.currentIndexChanged.connect(self.refresh_chart)
    return w

def _refresh_chart25(self):
    if not hasattr(self,"metric_chart"):return
    sid=self.monitor_server.currentData()
    if sid is None:self.metric_chart.set_data([],"监控趋势");return
    metric=self.chart_metric.currentData() or "cpu";seconds=int(self.chart_range.currentData() or 3600)
    server=next((x for x in self.servers() if x["id"]==sid),None)
    if not server:return
    rows=self.history.query(sid,metric,time.time()-seconds)
    labels={"cpu":"CPU 使用率 (%)","memory":"内存使用率 (%)","disk":"磁盘使用率 (%)","load1":"Load 1m","latency_ms":"TCP 延迟 (ms)"}
    self.metric_chart.set_data(rows,f"{server['name']} · {labels.get(metric,metric)}")
    self.metric_detail.setText(f"曲线点数：{len(rows)} · 本地数据库：{self.history.path}")

MainWindow.dashboard=_dashboard25
MainWindow.refresh_dashboard=_refresh_dashboard25
MainWindow.monitor_page=_monitor_page25
MainWindow.refresh_chart=_refresh_chart25

_old_metrics_ready25=MainWindow.metrics_ready
def _metrics_ready25(self,results):
    _old_metrics_ready25(self,results)
    if hasattr(self,"metric_table"):
        self.metric_table.setColumnCount(8)
        self.metric_table.setHorizontalHeaderLabels(["服务器","状态","CPU %","内存 %","磁盘 %","Load 1m","TCP延迟 ms","来源"])
        for i,(sid,name,m,err) in enumerate(results):
            if m:vals=[name,"在线",str(m.get("cpu","—")),str(m.get("memory","—")),str(m.get("disk","—")),str(m.get("load1","—")),str(m.get("latency_ms","不可测")),m.get("source","—")]
            else:vals=[name,"离线","—","—","—","—","—",err or "连接失败"]
            for j,v in enumerate(vals):self.metric_table.setItem(i,j,QTableWidgetItem(str(v)))
    self.refresh_dashboard();self.refresh_chart()
MainWindow.metrics_ready=_metrics_ready25
'''

# Full settings page: sampling cadence, retention, TCP timeout, alert thresholds, CSV export.
ui += r'''
def _settings25(self):
    w=QWidget();outer=QVBoxLayout(w);f,fl=card("监控与数据设置","所有监控历史保存在本机，不上传云端。")
    form=QFormLayout()
    specs=[("cfg_interval","采集间隔（秒）",5,300,"monitor_interval_sec",15),
           ("cfg_retention","历史保留期限（天）",1,3650,"retention_days",30),
           ("cfg_latency_timeout","TCP探测超时（秒）",1,15,"latency_timeout_sec",3),
           ("cfg_latency_warning","延迟告警阈值（ms）",1,10000,"latency_warning_ms",200),
           ("cfg_cpu","CPU告警阈值（%）",1,100,"cpu_alert",85),
           ("cfg_memory","内存告警阈值（%）",1,100,"memory_alert",90),
           ("cfg_disk","磁盘告警阈值（%）",1,100,"disk_alert",85)]
    for attr,label,lo,hi,key,default in specs:
        box=QSpinBox();box.setRange(lo,hi);box.setValue(int(self.settings_store.value(key,default)));setattr(self,attr,box);form.addRow(label,box)
    fl.addLayout(form);row=QHBoxLayout()
    row.addWidget(mkbtn("保存设置",self.save_monitor_settings));row.addWidget(mkbtn("清理过期数据",self.purge_monitor_history))
    row.addWidget(mkbtn("导出历史 CSV",self.export_monitor_history));row.addWidget(mkbtn("打开数据目录",self.open_monitor_data_folder));fl.addLayout(row)
    outer.addWidget(f)
    info,il=card("本地数据说明")
    for text in ["数据库：metrics_history.db（SQLite），与 EXE 分开保存，升级程序不会覆盖历史数据。",
                 "默认保留 30 天，可自由设置 1–3650 天；例如设置 30 天即可保留一个月的监控曲线。",
                 "数据字段：CPU、内存、磁盘、Load 1m、TCP 延迟、采集来源和采集时间。",
                 "延迟是连接服务器 SSH TCP 端口的耗时，不是 ICMP Ping；超时或端口不可达时显示“不可测”。",
                 "建议定期导出 CSV 归档；清理过期记录不会删除保留期限内的数据。"]:
        lab=QLabel("• "+text);lab.setWordWrap(True);lab.setStyleSheet("border:0;padding:6px");il.addWidget(lab)
    outer.addWidget(info);outer.addStretch();return w

def _save_settings25(self):
    vals={"monitor_interval_sec":self.cfg_interval.value(),"retention_days":self.cfg_retention.value(),
          "latency_timeout_sec":self.cfg_latency_timeout.value(),"latency_warning_ms":self.cfg_latency_warning.value(),
          "cpu_alert":self.cfg_cpu.value(),"memory_alert":self.cfg_memory.value(),"disk_alert":self.cfg_disk.value()}
    for k,v in vals.items():self.settings_store.setValue(k,v)
    self.timer.setInterval(vals["monitor_interval_sec"]*1000)
    deleted=self.history.purge(vals["retention_days"])
    QMessageBox.information(self,"设置已保存",f"设置已保存，已清理 {deleted} 条过期记录。")
    self.refresh_dashboard();self.refresh_chart()

def _purge_history25(self):
    days=int(self.settings_store.value("retention_days",30));n=self.history.purge(days)
    QMessageBox.information(self,"清理完成",f"已清理 {n} 条超过 {days} 天的数据。");self.refresh_chart()

def _export_history25(self):
    path,_=QFileDialog.getSaveFileName(self,"导出监控历史",os.path.join(os.path.expanduser("~"),"OpsMaster_History.csv"),"CSV (*.csv)")
    if not path:return
    try:n=self.history.export_csv(path);QMessageBox.information(self,"导出成功",f"导出 {n} 条记录：\n{path}")
    except Exception as e:QMessageBox.critical(self,"导出失败",str(e))

def _open_history_dir25(self):QDesktopServices.openUrl(QUrl.fromLocalFile(self.history.directory))
MainWindow.settings=_settings25
MainWindow.save_monitor_settings=_save_settings25
MainWindow.purge_monitor_history=_purge_history25
MainWindow.export_monitor_history=_export_history25
MainWindow.open_monitor_data_folder=_open_history_dir25

# Remove stale history immediately on startup using the persisted retention policy.
'''

ui_path.write_text(ui,encoding="utf-8")


# ===== OpsMaster 2.6: six-month retention and Docker log viewer/export =====
ui_path = project / "opsmaster" / "ui.py"
ui = ui_path.read_text(encoding="utf-8")
# Six months (180 days) is the new default; keep a user-selected value if already configured.
ui = ui.replace("self.settings_store.value('retention_days',30)", "self.settings_store.value('retention_days',180)")
ui = ui.replace('("cfg_retention","历史保留期限（天）",1,3650,"retention_days",30)',
                '("cfg_retention","历史保留期限（天）",1,3650,"retention_days",180)')
ui = ui.replace('("30 天",2592000)', '("30 天",2592000),("半年（180天）",15552000)')
# Extend monitor page with explicit export of the currently selected metric/time window.
ui = ui.replace('bar.addWidget(mkbtn("刷新曲线",self.refresh_chart));l.addLayout(bar)',
                'bar.addWidget(mkbtn("刷新曲线",self.refresh_chart));bar.addWidget(mkbtn("导出当前曲线 CSV",self.export_chart_csv));l.addLayout(bar)')
ui += r'''

# Export the currently selected server/metric/range as a portable CSV file.
def _export_chart_csv26(self):
    if not hasattr(self,"metric_chart"):return
    sid=self.monitor_server.currentData()
    if sid is None:
        QMessageBox.warning(self,"导出失败","请先选择服务器");return
    metric=self.chart_metric.currentData() or "cpu"
    seconds=int(self.chart_range.currentData() or 3600)
    server=next((x for x in self.servers() if x["id"]==sid),None)
    if not server:return
    rows=self.history.query(sid,metric,time.time()-seconds)
    path,_=QFileDialog.getSaveFileName(self,"导出当前监控曲线",
        os.path.join(os.path.expanduser("~"),f"OpsMaster_{server['name']}_{metric}.csv"),"CSV (*.csv)")
    if not path:return
    try:
        with open(path,"w",newline="",encoding="utf-8-sig") as f:
            writer=csv.writer(f);writer.writerow(["服务器","指标","采集时间","数值"])
            for ts,value in rows:
                writer.writerow([server["name"],metric,datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S"),value])
        QMessageBox.information(self,"导出完成",f"已导出 {len(rows)} 个曲线点：\n{path}")
    except Exception as exc:QMessageBox.critical(self,"导出失败",str(exc))
MainWindow.export_chart_csv=_export_chart_csv26

# Dedicated Docker log panel: select a container, tail a configurable number of lines,
# refresh on demand, and save the visible output as UTF-8 text.
_original_command_page26 = MainWindow.command_page
def _command_page26(self,kind):
    page=_original_command_page26(self,kind)
    if kind!="docker":return page
    layout=page.layout()
    row=QHBoxLayout()
    self.docker_log_container=QLineEdit()
    self.docker_log_container.setPlaceholderText("输入容器 ID / 名称")
    self.docker_log_lines=QSpinBox();self.docker_log_lines.setRange(10,20000);self.docker_log_lines.setValue(500)
    self.docker_log_lines.setSuffix(" 行")
    row.addWidget(QLabel("日志容器"));row.addWidget(self.docker_log_container,2)
    row.addWidget(QLabel("读取行数"));row.addWidget(self.docker_log_lines)
    row.addWidget(mkbtn("查看日志",self.load_docker_logs))
    row.addWidget(mkbtn("导出日志",self.export_docker_logs))
    layout.addLayout(row)
    self.docker_log_output=QPlainTextEdit()
    self.docker_log_output.setReadOnly(True)
    self.docker_log_output.setPlaceholderText("选择服务器并输入容器 ID / 名称，点击“查看日志”。")
    layout.addWidget(self.docker_log_output,2)
    return page

def _load_docker_logs26(self):
    server=self.combo(self.docker_server)
    container=self.docker_log_container.text().strip()
    if not server:
        QMessageBox.warning(self,"查看日志","请先选择服务器");return
    if not container:
        QMessageBox.warning(self,"查看日志","请输入容器 ID 或名称");return
    # Validate as a Docker container identifier/name; reject shell metacharacters.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}",container):
        QMessageBox.warning(self,"参数错误","容器 ID / 名称仅允许字母、数字、点、下划线和短横线");return
    count=self.docker_log_lines.value()
    cmd=f"docker logs --timestamps --tail {count} {shlex.quote(container)} 2>&1"
    self.docker_log_output.setPlainText("正在读取容器日志…")
    self.task(server,cmd,lambda r,e:self.docker_log_output.setPlainText(e if e else r["output"]),90)

def _export_docker_logs26(self):
    if not hasattr(self,"docker_log_output"):return
    content=self.docker_log_output.toPlainText()
    if not content.strip():
        QMessageBox.information(self,"导出日志","当前没有可导出的日志内容");return
    name=(self.docker_log_container.text().strip() or "container").replace(" ","_")
    path,_=QFileDialog.getSaveFileName(self,"导出 Docker 日志",
        os.path.join(os.path.expanduser("~"),f"docker_{name}_logs.txt"),"文本文件 (*.txt);;日志文件 (*.log);;所有文件 (*)")
    if not path:return
    try:
        with open(path,"w",encoding="utf-8-sig",newline="") as f:f.write(content)
        QMessageBox.information(self,"导出完成",f"日志已导出：\n{path}")
    except Exception as exc:QMessageBox.critical(self,"导出失败",str(exc))

MainWindow.command_page=_command_page26
MainWindow.load_docker_logs=_load_docker_logs26
MainWindow.export_docker_logs=_export_docker_logs26
'''
ui_path.write_text(ui,encoding="utf-8")

# OpsMaster 2.7 full report feature is appended below.

# Full-fleet report: all stored samples to CSV and per-server/per-metric trend pages to PDF.
ui_path = project / "opsmaster" / "ui.py"
ui = ui_path.read_text(encoding="utf-8")
ui = ui.replace("from PySide6.QtGui import QPainter,QPen,QColor,QFont,QDesktopServices","from PySide6.QtGui import QPainter,QPen,QColor,QFont,QDesktopServices,QPdfWriter",1)
a = 'row.addWidget(mkbtn("导出历史 CSV",self.export_monitor_history));row.addWidget(mkbtn("打开数据目录",self.open_monitor_data_folder));fl.addLayout(row)'
b = 'row.addWidget(mkbtn("导出历史 CSV",self.export_monitor_history));row.addWidget(mkbtn("生成完整报告（PDF+CSV）",self.export_full_monitor_report));row.addWidget(mkbtn("打开数据目录",self.open_monitor_data_folder));fl.addLayout(row)'
if ui.count(a)!=1: raise SystemExit("report button anchor mismatch")
ui=ui.replace(a,b,1)
ui += r'''
def _export_full_monitor_report27(self):
    folder=QFileDialog.getExistingDirectory(self,"选择报告目录",os.path.expanduser("~"))
    if not folder:return
    stamp=datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    pdfpath=os.path.join(folder,"OpsMaster_Report_"+stamp+".pdf")
    csvpath=os.path.join(folder,"OpsMaster_AllMetrics_"+stamp+".csv")
    metrics=[("CPU","cpu","%"),("Memory","memory","%"),("Disk","disk","%"),("Load1","load1",""),("TCP latency","latency_ms","ms")]
    names={int(s["id"]):s.get("name",str(s["id"])) for s in self.servers()}
    painter=None
    try:
        with sqlite3.connect(self.history.path,timeout=60) as c:
            c.row_factory=sqlite3.Row
            rows=c.execute("SELECT server_id,ts,cpu,memory,disk,load1,latency_ms,source FROM metrics ORDER BY ts").fetchall()
        if not rows:
            QMessageBox.information(self,"报告","暂无历史监控数据");return
        with open(csvpath,"w",newline="",encoding="utf-8-sig") as f:
            w=csv.writer(f);w.writerow(["ServerID","Server","Timestamp","CPU%","Memory%","Disk%","Load1","TCP_ms","Source"])
            for r in rows:
                sid=int(r["server_id"])
                w.writerow([sid,names.get(sid,str(sid)),datetime.datetime.fromtimestamp(r["ts"]).strftime("%Y-%m-%d %H:%M:%S"),r["cpu"],r["memory"],r["disk"],r["load1"],r["latency_ms"],r["source"]])
        groups={}
        for r in rows:groups.setdefault(int(r["server_id"]),[]).append(r)
        pdf=QPdfWriter(pdfpath);pdf.setResolution(96);painter=QPainter()
        if not painter.begin(pdf):raise RuntimeError("PDF 初始化失败")
        W,H=pdf.width(),pdf.height();L=55
        def txt(x,y,s,size=9):
            painter.setFont(QFont("Microsoft YaHei UI",size));painter.setPen(QColor("#172536"));painter.drawText(int(x),int(y),str(s))
        def header(s,sub=""):
            painter.fillRect(0,0,W,H,QColor("white"));txt(L,48,s,17);txt(L,72,sub,8)
            painter.setPen(QPen(QColor("#bdc9d4"),1));painter.drawLine(L,88,W-L,88)
        start=datetime.datetime.fromtimestamp(rows[0]["ts"]).strftime("%F %T")
        end=datetime.datetime.fromtimestamp(rows[-1]["ts"]).strftime("%F %T")
        header("OpsMaster Full Monitoring Report",f"Generated {datetime.datetime.now():%F %T} | Data {start} to {end}")
        txt(L,125,f"Servers: {len(groups)} | Complete records: {len(rows)} | CPU, memory, disk, Load1, TCP latency")
        txt(L,165,"Statistics by server and metric",13);y=195
        for sid,items in sorted(groups.items()):
            for title,key,unit in metrics:
                v=[float(r[key]) for r in items if r[key] is not None]
                if not v:continue
                if y>H-55:pdf.newPage();header("Statistics (continued)");y=120
                txt(L,y,f"{names.get(sid,str(sid))} / {title}: n={len(v)}, avg={sum(v)/len(v):.2f}{unit}, min={min(v):.2f}{unit}, max={max(v):.2f}{unit}",8);y+=19
        for sid,items in sorted(groups.items()):
            for title,key,unit in metrics:
                pts=[(float(r["ts"]),float(r[key])) for r in items if r[key] is not None]
                if not pts:continue
                pdf.newPage();header(f"{names.get(sid,str(sid))} - {title}",f"{len(pts)} samples")
                vals=[v for _,v in pts];lo=min(vals);hi=max(vals)
                if hi<=lo:hi=lo+1
                lo-=(hi-lo)*.08;hi+=(hi-lo)*.08
                gx=L+55;gy=130;gw=W-2*L-75;gh=H-255
                for i in range(5):
                    yy=gy+int(gh*i/4);painter.setPen(QPen(QColor("#dce4ec"),1));painter.drawLine(gx,yy,gx+gw,yy);txt(L,yy+4,f"{hi-(hi-lo)*i/4:.2f}{unit}",7)
                t0=pts[0][0];t1=pts[-1][0] if pts[-1][0]>t0 else t0+1
                painter.setPen(QPen(QColor("#168b83"),2));prev=None
                for ts,v in pts:
                    cur=(int(gx+(ts-t0)/(t1-t0)*gw),int(gy+(hi-v)/(hi-lo)*gh))
                    if prev:painter.drawLine(prev[0],prev[1],cur[0],cur[1])
                    prev=cur
                txt(L,H-65,f"Average {sum(vals)/len(vals):.2f}{unit} | Min {min(vals):.2f}{unit} | Max {max(vals):.2f}{unit} | Points {len(pts)}",9)
        painter.end();painter=None
        QMessageBox.information(self,"报告完成",f"PDF: {pdfpath}\n\nCSV: {csvpath}\n\n{len(rows)} records from {len(groups)} servers.")
    except Exception as e:
        if painter:
            try:painter.end()
            except Exception:pass
        QMessageBox.critical(self,"导出失败",str(e))
MainWindow.export_full_monitor_report=_export_full_monitor_report27
'''
ui_path.write_text(ui,encoding="utf-8")


# SFTP upload and download progress support.
# Read the finalized UI after the earlier patch stages, then persist these changes.
source = path.read_text(encoding="utf-8")

upload_anchor = 'if f:self.with_sftp(lambda sf:sf.put(f,posixpath.join(self.remote_path.text().rstrip("/") or "/",os.path.basename(f))));self.sftp_list()'
if source.count(upload_anchor) != 1:
    raise SystemExit("SFTP upload handler anchor mismatch")
source = source.replace(upload_anchor, 'if f:self.upload_sftp_with_progress(f)', 1)

download_anchor = 'if target:self.with_sftp(lambda sf:sf.get(posixpath.join(self.remote_path.text().rstrip("/") or "/",name),target))'
if source.count(download_anchor) != 1:
    raise SystemExit("SFTP download handler anchor mismatch")
source = source.replace(
    download_anchor,
    'if target:self.download_sftp_with_progress(remote_path_join(self.remote_path.text().rstrip("/") or "/",name),target)',
    1,
)

ssh_import = "from .ssh import SSHClient,get_password,set_password,delete_password"
if source.count(ssh_import) != 1:
    raise SystemExit("SFTP helper import anchor mismatch")
source = source.replace(
    ssh_import,
    ssh_import + "\nfrom .sftp_progress import remote_path_join, sftp_get_with_progress, sftp_put_with_progress",
    1,
)

core_import = "from PySide6.QtCore import"
widgets_import = "from PySide6.QtWidgets import"
if core_import not in source or widgets_import not in source:
    raise SystemExit("Qt import anchor mismatch")
source = source.replace(core_import, core_import + " QObject,Signal,", 1)
source = source.replace(widgets_import, widgets_import + " QProgressDialog,", 1)

source += r'''
class _SFTPTransferProgressBridge(QObject):
    progress=Signal(object)
    finished=Signal(bool)

def _opsmaster_sftp_transfer_with_progress(self, local_file, remote, direction):
    action="上传" if direction=="upload" else "下载"
    dialog=QProgressDialog(f"正在{action}文件…","",0,100,self)
    dialog.setWindowTitle(f"SFTP 文件{action}")
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(0)
    dialog.setCancelButton(None)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    dialog.setValue(0)
    dialog.setLabelText(f"文件：{os.path.basename(local_file)}\n等待 SFTP worker…")
    if direction=="download":
        dialog.setRange(0,0)
    bridge=_SFTPTransferProgressBridge(self)
    self._sftp_transfer_bridge=bridge
    self._sftp_transfer_dialog=dialog

    def update_ui(progress):
        mb=1024*1024
        if progress.percent is None:
            dialog.setRange(0,0)
        else:
            dialog.setRange(0,100)
            dialog.setValue(int(round(progress.percent)))
        total_text="未知" if progress.total is None else f"{progress.total/mb:.2f} MB"
        dialog.setLabelText(
            f"文件：{os.path.basename(local_file)}\n"
            f"已{action}：{progress.transferred/mb:.2f} MB / {total_text}"
        )

    def finish_ui(success):
        if success:
            dialog.setRange(0,100)
            dialog.setValue(100)
            dialog.setLabelText(f"{action}完成：{os.path.basename(local_file)}")
            self.statusBar().showMessage(f"SFTP {action}完成：{os.path.basename(local_file)}",5000)
            if direction=="upload":
                self.sftp_list()
        dialog.close()
        if getattr(self,"_sftp_transfer_bridge",None) is bridge:
            self._sftp_transfer_bridge=None
            self._sftp_transfer_dialog=None

    bridge.progress.connect(update_ui)
    bridge.finished.connect(finish_ui)
    dialog.show()

    completion_sent=[False]
    def finish_once(success):
        if not completion_sent[0]:
            completion_sent[0]=True
            bridge.finished.emit(success)

    def transfer(sf):
        success=False
        try:
            report=lambda progress:bridge.progress.emit(progress)
            if direction=="upload":
                sftp_put_with_progress(sf,local_file,remote,report)
            else:
                sftp_get_with_progress(sf,remote,local_file,report)
            success=True
        finally:
            finish_once(success)

    try:
        self.with_sftp(transfer)
    except Exception:
        finish_once(False)
        raise

def _opsmaster_upload_sftp_with_progress(self, local_file):
    remote=remote_path_join(
        self.remote_path.text().rstrip("/") or "/",
        os.path.basename(local_file),
    )
    _opsmaster_sftp_transfer_with_progress(self,local_file,remote,"upload")

def _opsmaster_download_sftp_with_progress(self, remote_file, local_file):
    _opsmaster_sftp_transfer_with_progress(self,local_file,remote_file,"download")

MainWindow.upload_sftp_with_progress=_opsmaster_upload_sftp_with_progress
MainWindow.download_sftp_with_progress=_opsmaster_download_sftp_with_progress
'''
helper_source_path = Path(__file__).resolve().parent / "src" / "opsmaster_core" / "sftp.py"
if not helper_source_path.is_file():
    raise SystemExit(f"SFTP helper source not found: {helper_source_path}")
helper_target = project / "opsmaster" / "sftp_progress.py"
helper_target.write_text(helper_source_path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(source, encoding="utf-8")

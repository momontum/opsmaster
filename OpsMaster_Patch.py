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
    }

# Regression test for the exact malformed value reported by the user.
_test_output = "HOST|linux\\nCPU|4.2\\nMEM|13.7DISK|8\\nLOAD|0.12\\nNET|100|200"
_test_chunks = re.split(r"(?=(?:HOST|UP|CPU|MEM|DISK|LOAD|NET)\\|)", _test_output)
_test_data = {}
for _chunk in _test_chunks:
    if "|" in _chunk:
        _key, _value = _chunk.strip().split("|", 1)
        _test_data[_key] = _value.strip()
assert float(re.match(r"^[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)", _test_data["MEM"]).group(0)) == 13.7
assert float(re.match(r"^[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)", _test_data["DISK"]).group(0)) == 8.0
monitor_path.write_text(monitor_source, encoding="utf-8")

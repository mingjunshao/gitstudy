import sys
import subprocess
import os
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                             QTabWidget, QPushButton, QLabel, QLineEdit, QTextEdit,
                             QComboBox, QFileDialog, QSplitter, QGroupBox, QFormLayout,
                             QListWidget, QListWidgetItem, QMessageBox, QDialog, QCheckBox,
                             QProgressBar, QDialogButtonBox)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QColor


class GitCommandThread(QThread):
    output_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, command, cwd, encoding='auto'):
        super().__init__()
        self.command = command
        self.cwd = cwd
        self.encoding = encoding
    
    def decode_output(self, data):
        """尝试多种编码解码输出"""
        if self.encoding != 'auto':
            try:
                return data.decode(self.encoding)
            except UnicodeDecodeError:
                pass
        
        encodings = ['utf-8', 'gbk', 'gb2312', 'gb18030', 'cp936', 'latin-1']
        
        for encoding in encodings:
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                continue
        
        # 如果所有编码都失败，使用 utf-8 替换模式
        return data.decode('utf-8', errors='replace')

    def run(self):
        try:
            # 使用二进制模式读取，然后手动解码
            process = subprocess.Popen(
                self.command,
                shell=True,
                cwd=self.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=False  # 二进制模式
            )

            output = []
            # 逐行读取并解码
            for line in process.stdout:
                line = self.decode_output(line).rstrip('\r\n')
                if line:  # 只发送非空行
                    output.append(line)
                    self.output_signal.emit(line)

            process.wait()
            success = process.returncode == 0
            full_output = '\n'.join(output)
            self.finished_signal.emit(success, full_output)
        except Exception as e:
            self.output_signal.emit(f"错误: {str(e)}")
            self.finished_signal.emit(False, str(e))


class GitToolGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.repo_path = ""
        self.command_history = []
        self.current_thread = None
        self.current_encoding = 'auto'  # 默认自动检测编码
        self.init_ui()

    def init_ui(self):
        self.args_layout = QVBoxLayout()
        self.args_widgets = []
        
        self.setWindowTitle('Git 操作工具')
        self.setGeometry(100, 100, 1500, 1000)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        path_group = QGroupBox('仓库路径信息')
        path_layout = QFormLayout()

        self.cache_path_edit = QLineEdit()
        self.cache_path_edit.setReadOnly(True)
        self.cache_path_edit.setText(os.path.expanduser('~'))

        self.repo_path_edit = QLineEdit()
        self.repo_path_edit.setReadOnly(True)
        self.repo_path_edit.setPlaceholderText('请选择Git仓库目录')

        self.select_repo_btn = QPushButton('选择仓库目录')
        self.select_repo_btn.clicked.connect(self.select_repository)

        path_layout.addRow('本地缓存位置:', self.cache_path_edit)
        path_layout.addRow('本地仓库位置:', self.repo_path_edit)
        
        # 添加编码选择
        encoding_layout = QHBoxLayout()
        encoding_layout.addWidget(QLabel('输出编码:'))
        self.encoding_combo = QComboBox()
        self.encoding_combo.addItems([
            '自动检测 (auto)',
            'UTF-8',
            'GBK',
            'GB2312',
            'GB18030',
            'CP936',
            'Latin-1'
        ])
        self.encoding_combo.currentIndexChanged.connect(self.on_encoding_changed)
        encoding_layout.addWidget(self.encoding_combo)
        path_layout.addRow('', encoding_layout)
        
        path_layout.addRow('', self.select_repo_btn)
        path_group.setLayout(path_layout)
        main_layout.addWidget(path_group)

        splitter = QSplitter(Qt.Vertical)

        command_widget = QWidget()
        command_layout = QVBoxLayout(command_widget)

        command_group = QGroupBox('Git 指令操作')
        command_group_layout = QVBoxLayout()

        self.command_category_combo = QComboBox()
        self.command_category_combo.addItems([
            '基础操作', '分支操作', '远程操作', '历史记录', '暂存与提交',
            '撤销与重置', '标签操作', '查看信息', '其他操作'
        ])
        self.command_category_combo.currentIndexChanged.connect(self.update_command_list)
        command_group_layout.addWidget(QLabel('指令类别:'))
        command_group_layout.addWidget(self.command_category_combo)

        self.command_combo = QComboBox()
        self.command_combo.currentIndexChanged.connect(self.update_command_display)
        command_group_layout.addWidget(QLabel('选择指令:'))
        command_group_layout.addWidget(self.command_combo)

        # 添加指令详细说明显示
        self.command_description = QTextEdit()
        self.command_description.setReadOnly(True)
        self.command_description.setMaximumHeight(120)
        self.command_description.setFont(QFont('Microsoft YaHei', 9))
        self.command_description.setStyleSheet("QTextEdit { background-color: #f0f8ff; border: 1px solid #d0d0d0; }")
        command_group_layout.addWidget(QLabel('指令功能说明:'))
        command_group_layout.addWidget(self.command_description)

        self.command_display = QLineEdit()
        self.command_display.setReadOnly(True)
        self.command_display.setPlaceholderText('实际执行的命令')
        command_group_layout.addWidget(QLabel('实际执行命令:'))
        command_group_layout.addWidget(self.command_display)

        command_group_layout.addLayout(self.args_layout)
        
        # 添加自定义命令输入
        self.use_custom_command = QCheckBox('使用自定义命令')
        self.use_custom_command.stateChanged.connect(self.toggle_custom_command)
        command_group_layout.addWidget(self.use_custom_command)
        
        self.custom_command_edit = QLineEdit()
        self.custom_command_edit.setPlaceholderText('输入任意Git命令，例如: git log --graph --oneline')
        self.custom_command_edit.setEnabled(False)
        command_group_layout.addWidget(QLabel('自定义命令:'))
        command_group_layout.addWidget(self.custom_command_edit)
        
        # 添加复制按钮
        copy_layout = QHBoxLayout()
        self.copy_btn = QPushButton('复制命令')
        self.copy_btn.clicked.connect(self.copy_command)
        copy_layout.addWidget(self.copy_btn)
        
        self.execute_btn = QPushButton('执行命令')
        self.execute_btn.clicked.connect(self.execute_command)
        self.execute_btn.setEnabled(False)
        copy_layout.addWidget(self.execute_btn)
        command_group_layout.addLayout(copy_layout)
        
        self.update_command_list()

        command_group.setLayout(command_group_layout)
        command_layout.addWidget(command_group)

        splitter.addWidget(command_widget)

        output_tab = QTabWidget()

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont('Consolas', 9))
        output_tab.addTab(self.log_text, '操作日志')

        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setFont(QFont('Consolas', 9))
        output_tab.addTab(self.result_text, '执行结果')

        self.history_list = QListWidget()
        output_tab.addTab(self.history_list, '历史记录')

        splitter.addWidget(output_tab)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)

        main_layout.addWidget(splitter)

        self.log('Git 操作工具已启动')

    def get_commands_by_category(self):
        return {
            '基础操作': [
                ('git init', '初始化仓库', [], 
                 '在当前目录创建一个新的空 Git 仓库。会在目录中生成 .git 文件夹，用于存储 Git 的版本控制信息。'),
                ('git clone <url>', '克隆远程仓库', [('url', '仓库URL')],
                 '从远程仓库 URL 下载完整的代码库到本地。会在本地创建一个包含完整历史记录的仓库副本。'),
                ('git status', '查看状态', [],
                 '显示工作区和暂存区的状态。可以看到哪些文件被修改了、哪些已暂存、哪些还未被 Git 追踪。'),
                ('git add <file>', '添加文件', [('file', '文件路径')],
                 '将指定的文件添加到暂存区（Stage）。可以使用通配符，例如 git add *.py 添加所有 Python 文件。'),
                ('git add .', '添加所有文件', [],
                 '将当前目录下所有修改的文件和新文件添加到暂存区。注意：不会添加被 .gitignore 忽略的文件。'),
                ('git commit -m "<message>"', '提交更改', [('message', '提交信息')],
                 '将暂存区的更改永久保存到本地仓库。提交信息应该清晰描述这次更改的内容。'),
                ('git push', '推送到远程', [],
                 '将本地仓库的提交推送到远程仓库。这会更新远程仓库的分支以匹配你的本地分支。'),
                ('git pull', '拉取更新', [],
                 '从远程仓库获取最新更改并合并到当前本地分支。相当于 git fetch + git merge。'),
                ('git fetch', '获取远程更新', [],
                 '从远程仓库下载最新的提交、分支和标签，但不会自动合并到你的工作区。')
            ],
            '分支操作': [
                ('git branch', '查看分支', [],
                 '列出所有本地分支。当前分支前面会有 * 标记。'),
                ('git branch -a', '查看所有分支', [],
                 '列出所有本地和远程分支。远程分支会以 remotes/ 开头。'),
                ('git branch <name>', '创建分支', [('name', '分支名称')],
                 '基于当前分支创建一个新的分支，但不会自动切换到新分支。'),
                ('git checkout <branch>', '切换分支', [('branch', '分支名称')],
                 '切换到指定的分支。会更新工作区文件以匹配该分支的内容。'),
                ('git checkout -b <name>', '创建并切换分支', [('name', '分支名称')],
                 '创建一个新分支并立即切换到该分支。是 git branch + git checkout 的组合。'),
                ('git merge <branch>', '合并分支', [('branch', '分支名称')],
                 '将指定分支的更改合并到当前分支。如果有冲突需要手动解决。'),
                ('git branch -d <name>', '删除分支', [('name', '分支名称')],
                 '安全删除一个已合并的分支。如果分支未合并会拒绝删除。'),
                ('git branch -D <name>', '强制删除分支', [('name', '分支名称')],
                 '强制删除分支，无论是否已合并。谨慎使用，可能会丢失未合并的工作。')
            ],
            '远程操作': [
                ('git remote -v', '查看远程仓库', [],
                 '显示所有配置的远程仓库及其 URL。-v 表示 verbose，会显示详细信息。'),
                ('git remote add <name> <url>', '添加远程仓库', [('name', '名称'), ('url', 'URL')],
                 '添加一个新的远程仓库。通常远程仓库名为 origin。'),
                ('git remote remove <name>', '删除远程仓库', [('name', '名称')],
                 '删除指定的远程仓库配置。'),
                ('git push origin <branch>', '推送分支', [('branch', '分支名称')],
                 '将指定的本地分支推送到远程 origin 仓库。'),
                ('git push --tags', '推送标签', [],
                 '将所有本地标签推送到远程仓库。'),
                ('git pull origin <branch>', '拉取分支', [('branch', '分支名称')],
                 '从远程 origin 拉取指定分支并合并到当前分支。')
            ],
            '历史记录': [
                ('git log', '查看提交历史', [],
                 '显示当前分支的所有提交历史记录，按时间倒序排列。包含提交者、日期和提交信息。'),
                ('git log --oneline', '简洁历史', [],
                 '以简洁的单行格式显示提交历史。每行显示短哈希和提交信息。'),
                ('git log --graph', '图形化历史', [],
                 '以 ASCII 图形显示分支合并历史。可以清楚看到分支的创建和合并。'),
                ('git log -n <count>', '显示N条记录', [('count', '数量')],
                 '只显示最近的指定数量的提交记录。'),
                ('git diff', '查看差异', [],
                 '显示工作区和暂存区之间的差异，即哪些修改还没有暂存。'),
                ('git diff --staged', '查看暂存差异', [],
                 '显示暂存区和最后一次提交之间的差异，即哪些修改已暂存但未提交。'),
                ('git show <commit>', '查看提交详情', [('commit', '提交哈希')],
                 '显示指定提交的详细信息，包括修改的内容和差异。')
            ],
            '暂存与提交': [
                ('git stash', '暂存更改', [],
                 '将当前未提交的更改（包括暂存的）保存起来，让工作区变干净。便于切换分支。'),
                ('git stash list', '查看暂存列表', [],
                 '列出所有的暂存记录，每个记录都有一个编号（如 stash@{0}）。'),
                ('git stash pop', '恢复暂存', [],
                 '恢复最近一次暂存的更改，并从暂存列表中删除该记录。'),
                ('git stash drop', '删除暂存', [],
                 '删除最近一次的暂存记录，不会恢复这些更改。'),
                ('git commit --amend', '修改上次提交', [],
                 '修改最近一次提交。可以用新的更改替换上次提交，或只修改提交信息。'),
                ('git reset HEAD <file>', '取消暂存', [('file', '文件路径')],
                 '将文件从暂存区移回工作区，但保留文件的修改内容。')
            ],
            '撤销与重置': [
                ('git reset --soft HEAD~1', '软重置(保留更改)', [],
                 '撤销最近一次提交，但保留所有更改在暂存区。可以重新提交这些更改。'),
                ('git reset --mixed HEAD~1', '混合重置', [],
                 '撤销最近一次提交，保留更改在工作区（未暂存）。这是默认的重置模式。'),
                ('git reset --hard HEAD~1', '硬重置(丢弃更改)', [],
                 '撤销最近一次提交，并丢弃所有相关的更改。慎用！可能会丢失工作。'),
                ('git checkout -- <file>', '放弃文件修改', [('file', '文件路径')],
                 '丢弃工作区中文件的修改，恢复到最后一次提交时的状态。'),
                ('git clean -f', '删除未跟踪文件', [],
                 '删除所有未被 Git 跟踪的文件。不会删除被忽略的文件。'),
                ('git clean -fd', '删除未跟踪文件和目录', [],
                 '删除所有未被 Git 跟踪的文件和目录。')
            ],
            '标签操作': [
                ('git tag', '查看标签', [],
                 '列出所有已创建的标签。'),
                ('git tag <name>', '创建标签', [('name', '标签名称')],
                 '在当前提交上创建一个轻量级标签。'),
                ('git tag -a <name> -m "<msg>"', '创建带注释标签', [('name', '标签名'), ('msg', '说明')],
                 '创建一个带注释的标签，包含标签信息、创建者和日期。通常用于版本发布。'),
                ('git tag -d <name>', '删除标签', [('name', '标签名称')],
                 '删除指定的本地标签。'),
                ('git push origin <tag>', '推送标签', [('tag', '标签名称')],
                 '将指定标签推送到远程仓库。')
            ],
            '查看信息': [
                ('git config --list', '查看配置', [],
                 '显示当前 Git 的所有配置信息，包括用户名、邮箱等。'),
                ('git config user.name', '查看用户名', [],
                 '显示当前配置的 Git 用户名。'),
                ('git config user.email', '查看邮箱', [],
                 '显示当前配置的 Git 邮箱地址。'),
                ('git ls-files', '查看跟踪文件', [],
                 '列出所有被 Git 跟踪的文件。'),
                ('git reflog', '查看引用日志', [],
                 '显示本地仓库的所有操作记录。可以用于恢复误删除的分支或提交。'),
                ('git rev-parse HEAD', '获取当前HEAD', [],
                 '显示当前 HEAD 指向的提交的完整哈希值。')
            ],
            '其他操作': [
                ('git rebase <branch>', '变基', [('branch', '分支名称')],
                 '将当前分支的提交在指定分支上重放。可以保持提交历史线性。'),
                ('git cherry-pick <commit>', '挑选提交', [('commit', '提交哈希')],
                 '选择某个特定的提交，并将其应用到当前分支。'),
                ('git blame <file>', '查看文件修改历史', [('file', '文件路径')],
                 '显示文件的每一行是由谁最后修改的，以及修改的提交信息。'),
                ('git bisect start', '二分查找开始', [],
                 '开始二分查找，用于定位哪个提交引入了 bug。'),
                ('git archive', '打包仓库', [],
                 '将仓库打包成压缩文件（如 tar 或 zip）。'),
                ('git gc', '垃圾回收', [],
                 '清理 Git 仓库中的不必要文件，优化仓库性能。')
            ]
        }

    def update_command_list(self):
        category = self.command_category_combo.currentText()
        commands = self.get_commands_by_category().get(category, [])
        self.command_combo.clear()
        for cmd_template, desc, args, _ in commands:
            self.command_combo.addItem(f"{desc} - {cmd_template}", (cmd_template, args))
        self.update_command_display()

    def update_command_display(self):
        self.clear_args_layout()
        index = self.command_combo.currentIndex()
        if index < 0:
            return

        category = self.command_category_combo.currentText()
        commands = self.get_commands_by_category().get(category, [])
        if index < len(commands):
            cmd_template, _, args, description = commands[index]
            self.command_description.setText(description)
        else:
            self.command_description.clear()

        # 获取当前命令信息
        data = self.command_combo.itemData(index)
        if data:
            cmd_template, args = data
            display_cmd = cmd_template

            for arg_name, arg_desc in args:
                arg_edit = QLineEdit()
                arg_edit.setPlaceholderText(f"{arg_desc}")
                arg_edit.textChanged.connect(self.update_command_from_args)
                self.args_widgets.append(arg_edit)

                arg_layout = QHBoxLayout()
                arg_layout.addWidget(QLabel(f"{arg_desc}:"))
                arg_layout.addWidget(arg_edit)
                self.args_layout.addLayout(arg_layout)

            self.command_display.setText(display_cmd)

    def clear_args_layout(self):
        self.args_widgets = []
        while self.args_layout.count():
            child = self.args_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
            elif child.layout():
                self.clear_layout(child.layout())

    def update_command_from_args(self):
        index = self.command_combo.currentIndex()
        if index < 0:
            return

        data = self.command_combo.itemData(index)
        if not data:
            return
        
        cmd_template, args_def = data
        cmd = cmd_template

        for i, (arg_name, arg_desc) in enumerate(args_def):
            if i < len(self.args_widgets):
                value = self.args_widgets[i].text()
                placeholder = f"<{arg_name}>"
                cmd = cmd.replace(placeholder, value)

        self.command_display.setText(cmd)

    def select_repository(self):
        path = QFileDialog.getExistingDirectory(self, '选择Git仓库目录')
        if path:
            self.repo_path = path
            self.repo_path_edit.setText(path)
            self.execute_btn.setEnabled(True)
            self.log(f'已选择仓库: {path}')
            if os.path.exists(os.path.join(path, '.git')):
                self.log('检测到Git仓库')
            else:
                self.log('警告: 当前目录不是Git仓库')

    def log(self, message):
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.log_text.append(f'[{timestamp}] {message}')
    
    def on_encoding_changed(self, index):
        """处理编码选择变化"""
        encoding_map = {
            0: 'auto',
            1: 'utf-8',
            2: 'gbk',
            3: 'gb2312',
            4: 'gb18030',
            5: 'cp936',
            6: 'latin-1'
        }
        self.current_encoding = encoding_map.get(index, 'auto')
        if self.current_encoding == 'auto':
            self.log('🔧 已设置为自动检测编码模式')
        else:
            self.log(f'🔧 已设置编码为: {self.current_encoding}')
    
    def toggle_custom_command(self, state):
        if state == Qt.Checked:
            self.custom_command_edit.setEnabled(True)
            self.command_category_combo.setEnabled(False)
            self.command_combo.setEnabled(False)
            self.command_description.setEnabled(False)
            self.command_description.setText('自定义命令模式：你可以输入任意 Git 命令。请确保命令语法正确。')
        else:
            self.custom_command_edit.setEnabled(False)
            self.command_category_combo.setEnabled(True)
            self.command_combo.setEnabled(True)
            self.command_description.setEnabled(True)
            self.update_command_display()
    
    def copy_command(self):
        if self.use_custom_command.isChecked():
            cmd = self.custom_command_edit.text()
        else:
            cmd = self.command_display.text()
        
        clipboard = QApplication.clipboard()
        clipboard.setText(cmd)
        self.log(f'已复制命令: {cmd}')

    def execute_command(self):
        if not self.repo_path:
            QMessageBox.warning(self, '警告', '请先选择仓库目录')
            return
        
        if self.use_custom_command.isChecked():
            command = self.custom_command_edit.text()
        else:
            command = self.command_display.text()
        
        if not command:
            QMessageBox.warning(self, '警告', '请选择或输入命令')
            return
        
        self.log(f'执行命令: {command}')
        
        self.history_list.insertItem(0, QListWidgetItem(f'{datetime.now().strftime("%H:%M:%S")} - {command}'))
        self.command_history.append((datetime.now(), command))
        
        self.current_thread = GitCommandThread(command, self.repo_path, self.current_encoding)
        self.current_thread.output_signal.connect(self.result_text.append)
        self.current_thread.finished_signal.connect(self.on_command_finished)
        self.execute_btn.setEnabled(False)
        self.copy_btn.setEnabled(False)
        self.result_text.clear()
        self.current_thread.start()
    
    def on_command_finished(self, success, output):
        if success:
            self.log('✅ 命令执行成功')
            
            # 显示成功的结果信息
            if output and output.strip():
                self.log('📋 执行结果:')
                
                # 根据输出内容判断并格式化显示
                lines = output.strip().split('\n')
                if len(lines) <= 5:
                    # 简短输出直接在日志中显示
                    for line in lines:
                        if line.strip():
                            self.log(f'   {line}')
                else:
                    # 长输出在日志中显示摘要
                    self.log(f'   共 {len(lines)} 行输出，详细内容请查看「执行结果」标签页')
                
                # 在结果区域添加格式化的成功信息
                self.result_text.append('\n' + '='*50)
                self.result_text.append('执行成功结果:')
                self.result_text.append('='*50)
                
                # 尝试根据命令类型进行特殊格式化
                current_cmd = ""
                if self.use_custom_command.isChecked():
                    current_cmd = self.custom_command_edit.text().strip()
                else:
                    current_cmd = self.command_display.text().strip()
                
                # 对特定命令进行格式化显示
                self.format_command_output(current_cmd, output)
        else:
            error_msg = f'❌ 命令执行失败'
            self.log(error_msg)
            
            # 显示详细的失败原因
            if output and output.strip():
                self.log('⚠️ 失败原因:')
                # 在日志中显示错误信息
                for line in output.split('\n'):
                    if line.strip():
                        self.log(f'   {line}')
                
                # 在结果区域也高亮显示错误
                self.result_text.append('\n' + '='*50)
                self.result_text.append('错误详情:')
                self.result_text.append('='*50)
                self.result_text.append(output)
        
        self.execute_btn.setEnabled(True)
        self.copy_btn.setEnabled(True)
    
    def format_command_output(self, command, output):
        """根据命令类型格式化输出结果"""
        # git status
        if 'status' in command:
            self.result_text.append('\n📊 状态概要:')
            self.result_text.append(output)
        
        # git log
        elif 'log' in command:
            self.result_text.append('\n📜 提交历史:')
            self.result_text.append(output)
        
        # git branch
        elif 'branch' in command and not ('add' in command or 'remove' in command):
            self.result_text.append('\n🌿 分支列表:')
            self.result_text.append(output)
        
        # git diff
        elif 'diff' in command:
            self.result_text.append('\n📝 文件差异:')
            self.result_text.append(output)
        
        # git remote
        elif 'remote' in command and '-v' in command:
            self.result_text.append('\n🌐 远程仓库信息:')
            self.result_text.append(output)
        
        # git config
        elif 'config' in command and '--list' in command:
            self.result_text.append('\n⚙️ 配置信息:')
            self.result_text.append(output)
        
        # git tag
        elif 'tag' in command and 'push' not in command:
            self.result_text.append('\n🏷️ 标签列表:')
            self.result_text.append(output)
        
        # 其他情况直接显示
        else:
            self.result_text.append(output)


def main():
    app = QApplication(sys.argv)
    window = GitToolGUI()
    window.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()

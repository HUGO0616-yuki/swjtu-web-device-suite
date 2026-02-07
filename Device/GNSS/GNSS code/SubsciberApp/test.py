import sys
from PyQt5.QtWidgets import QApplication, QMainWindow, QLabel

app = QApplication(sys.argv)
window = QMainWindow()
window.setWindowTitle("测试窗口")
window.setGeometry(100, 100, 400, 300)
label = QLabel("如果您能看到此窗口，则PyQt5正常工作", window)
label.move(100, 100)
window.show()
sys.exit(app.exec_())
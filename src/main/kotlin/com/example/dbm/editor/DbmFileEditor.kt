package com.example.dbm.editor

import com.example.dbm.DbmBundle
import com.intellij.openapi.fileEditor.FileEditor
import com.intellij.openapi.fileEditor.FileEditorState
import com.intellij.openapi.util.UserDataHolderBase
import com.intellij.openapi.vfs.VirtualFile
import java.awt.BorderLayout
import java.beans.PropertyChangeListener
import javax.swing.JComponent
import javax.swing.JLabel
import javax.swing.JPanel
import javax.swing.SwingConstants

/**
 * M0 스캐폴딩용 빈 전용 에디터.
 * 이후 마일스톤(M1)에서 좌측 JCEF 캔버스 + 우측 Swing 속성 패널의 분할 편집기로 확장한다.
 */
class DbmFileEditor(private val file: VirtualFile) : UserDataHolderBase(), FileEditor {

    private val panel: JPanel = JPanel(BorderLayout()).apply {
        add(JLabel(DbmBundle.message("editor.placeholder"), SwingConstants.CENTER), BorderLayout.CENTER)
    }

    override fun getComponent(): JComponent = panel
    override fun getPreferredFocusedComponent(): JComponent = panel
    override fun getName(): String = "DBM"
    override fun getFile(): VirtualFile = file
    override fun setState(state: FileEditorState) {}
    override fun isModified(): Boolean = false
    override fun isValid(): Boolean = file.isValid
    override fun addPropertyChangeListener(listener: PropertyChangeListener) {}
    override fun removePropertyChangeListener(listener: PropertyChangeListener) {}
    override fun dispose() {}
}

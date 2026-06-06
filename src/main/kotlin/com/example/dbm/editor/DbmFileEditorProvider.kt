package com.example.dbm.editor

import com.example.dbm.filetype.DbmFileType
import com.intellij.openapi.fileEditor.FileEditor
import com.intellij.openapi.fileEditor.FileEditorPolicy
import com.intellij.openapi.fileEditor.FileEditorProvider
import com.intellij.openapi.project.DumbAware
import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile

/** *.dbm.json 파일에 대해 전용 [DbmFileEditor] 를 제공한다. */
class DbmFileEditorProvider : FileEditorProvider, DumbAware {

    override fun accept(project: Project, file: VirtualFile): Boolean =
        file.fileType is DbmFileType

    override fun createEditor(project: Project, file: VirtualFile): FileEditor =
        DbmFileEditor(file)

    override fun getEditorTypeId(): String = "dbm-editor"

    // 전용 에디터를 먼저 띄우되, JSON 원문 텍스트 뷰도 보조 탭으로 남긴다.
    override fun getPolicy(): FileEditorPolicy = FileEditorPolicy.PLACE_BEFORE_DEFAULT_EDITOR
}

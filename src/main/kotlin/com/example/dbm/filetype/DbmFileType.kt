package com.example.dbm.filetype

import com.example.dbm.DbmBundle
import com.intellij.openapi.fileTypes.FileType
import javax.swing.Icon

/**
 * DBM 모델 파일 타입(*.dbm.json). 모델 정본은 텍스트(JSON)이며 바이너리가 아니다.
 * 단순 .json과 구분하기 위해 plugin.xml 에서 patterns="*.dbm.json" 으로 등록한다.
 */
class DbmFileType private constructor() : FileType {
    override fun getName(): String = "DBM Model"
    override fun getDescription(): String = DbmBundle.message("filetype.dbm.description")
    override fun getDefaultExtension(): String = "dbm.json"
    override fun getIcon(): Icon? = null
    override fun isBinary(): Boolean = false
    override fun isReadOnly(): Boolean = false

    companion object {
        @JvmField
        val INSTANCE: DbmFileType = DbmFileType()
    }
}

#!/usr/bin/env python3
"""
exerd_to_dbm.py — eXERD(.exerd) → DBM 모델(.dbm.json) 변환 참조 구현

목적
  1) (즉시 사용) binary-content 손상으로 eXERD가 못 여는 .exerd 파일에서
     정본 XML(xml-content.xml)만 읽어 모델을 복원한다.
  2) (명세) IntelliJ 플러그인의 ExerdImportService를 Kotlin으로 이식하기 위한
     알고리즘 레퍼런스. 각 단계는 Kotlin으로 1:1 포팅 가능하도록 작성.

.exerd 컨테이너 구조 (검증됨)
  [ "eXERD File" 헤더(가변, ~47B) ][ 표준 ZIP 아카이브 ]
  ZIP 안의 엔트리:
    - xml-content.xml   : XMI 2.0 모델(정본). 이것만 있으면 모델 복원 가능.
    - binary-content    : EMF 직렬화 캐시(로딩 속도용). 손상 시 eXERD 로드 실패 원인.
  ※ ZIP은 streaming 모드(general-purpose flag bit 3)로 기록되어 local header의
     압축크기가 0 → Python zipfile이 거부함. 따라서 raw DEFLATE로 직접 해제한다.

XMI 모델 스키마 (검증됨, ns: http://exerd.tomato.com/model)
  Document
    ├ databaseModel → schema(logicalName/physicalName) → tables*
    │   tables(UUID, logicalName, physicalName, comment)
    │     ├ columns(UUID, logicalName, physicalName, comment, domain→ref, notNull)
    │     │     └ memberships → value(xsi:type=
    │     │           e:PrimaryKeyMembership      → PK 구성 컬럼
    │     │           e:ColumnReference           → FK 컬럼(parentColumn→ref)
    │     │           e:InversionEntryMembership  → 인덱스 구성 컬럼)
    │     └ columnGroups(xsi:type=
    │           e:PrimaryKeyColumnGroup    → primaryKeyConstraint
    │           e:ForeignKeyColumnGroup    → foreignKeyConstraint(parentColumnGroup→ref PK그룹)
    │           e:InversionEntryColumnGroup→ 비유니크 인덱스)
    ├ domainDefinition → domain*(중첩 트리; UUID, name, suggestedDataType, suggestedDefaultValue)
    │     ※ suggestedDataType은 부모 도메인에서 상속됨 → 조상으로 climb 필요
    ├ businessAreas(logicalName, physicalName, tables) — eXERD 업무영역
    └ diagrams → diagramEntry — 시각적 배치(좌표)

핵심 주의
  - 타입 판별 속성은 xsi:type (xmi:type 아님): {http://www.w3.org/2001/XMLSchema-instance}type
  - 컬럼 datatype은 domain 참조 → 도메인 트리에서 suggestedDataType를 상속 해석
  - 식별자/관계는 물리명이 아닌 UUID로 연결

사용법
  python3 exerd_to_dbm.py input.exerd [-o output.dbm.json] [--ddl out.sql]
"""
from __future__ import annotations
import argparse, json, struct, sys, zlib, datetime, uuid as _uuid
import xml.etree.ElementTree as ET

XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"

# 단가/금액 계열 도메인은 사용자 규정상 민감정보로 자동 플래그
SENSITIVE_DOMAIN_HINTS = ("UnitPrice", "Amount", "Price", "Cost", "Salary", "Account")


# ---------------------------------------------------------------------------
# 1) 컨테이너 해제: .exerd 에서 xml-content.xml 추출
# ---------------------------------------------------------------------------
def extract_xml_content(path: str) -> bytes:
    """eXERD 헤더를 건너뛰고 ZIP 로컬 엔트리를 raw DEFLATE로 해제하여
    xml-content.xml 바이트를 반환한다. (Kotlin: java.util.zip.Inflater(true) 동일)"""
    with open(path, "rb") as f:
        raw = f.read()
    pos = 0
    while True:
        idx = raw.find(b"PK\x03\x04", pos)
        if idx < 0:
            raise ValueError("ZIP local header(PK\\x03\\x04)를 찾지 못했습니다. eXERD 파일이 아닙니다.")
        # ZIP local file header (30B 고정) 파싱
        (_sig, _ver, _flag, _method, _t, _d, _crc,
         _csize, _usize, fnlen, extralen) = struct.unpack("<IHHHHHIIIHH", raw[idx:idx + 30])
        name = raw[idx + 30: idx + 30 + fnlen].decode("utf-8", "replace")
        data_start = idx + 30 + fnlen + extralen
        d = zlib.decompressobj(-15)            # -15 = raw deflate(no header)
        out = d.decompress(raw[data_start:]) + d.flush()
        consumed = len(raw[data_start:]) - len(d.unused_data)
        if name.endswith("xml-content.xml"):
            return out
        pos = data_start + consumed            # 다음 엔트리로 진행


def ln(tag: str) -> str:
    return tag.split("}")[-1]


# ---------------------------------------------------------------------------
# 2) 도메인 카탈로그: UUID → (name, datatype[상속], default), 부모 링크
# ---------------------------------------------------------------------------
def build_domain_index(root: ET.Element):
    attrib_of: dict[str, dict] = {}
    parent_of: dict[str, str | None] = {}

    def walk(el, pu=None):
        if ln(el.tag) == "domain":
            u = el.attrib.get("UUID")
            if u:
                attrib_of[u] = dict(el.attrib)
                parent_of[u] = pu
                for c in el:
                    walk(c, u)
        else:
            for c in el:
                walk(c, pu)

    walk(root)

    def resolve_type(u: str | None) -> str:
        seen = set()
        while u and u not in seen:
            seen.add(u)
            dt = attrib_of.get(u, {}).get("suggestedDataType")
            if dt:
                return dt
            u = parent_of.get(u)
        return "VARCHAR"  # 안전 폴백

    def domain_name(u: str | None) -> str | None:
        return attrib_of.get(u, {}).get("name") if u else None

    def is_sensitive(u: str | None) -> bool:
        # 자신 또는 조상 도메인 이름에 민감 힌트가 포함되면 True
        seen = set()
        while u and u not in seen:
            seen.add(u)
            nm = attrib_of.get(u, {}).get("name", "") or ""
            if any(h.lower() in nm.lower() for h in SENSITIVE_DOMAIN_HINTS):
                return True
            u = parent_of.get(u)
        return False

    return resolve_type, domain_name, is_sensitive


# ---------------------------------------------------------------------------
# 3) XMI → 중간 모델 → DbmModel(dict)
# ---------------------------------------------------------------------------
def convert(xml_bytes: bytes) -> dict:
    root = ET.fromstring(xml_bytes)
    resolve_type, domain_name, is_sensitive = build_domain_index(root)

    doc_attr = root.attrib
    schema_name = None
    dbm = root.find("databaseModel")
    if dbm is not None:
        sc = dbm.find("schema")
        if sc is not None:
            schema_name = sc.attrib.get("physicalName")

    # 1차 패스: 테이블·컬럼 + PK/FK 그룹 인덱스 구축
    tables_out = []
    pkgroup_to_table_id = {}       # PK columnGroup UUID -> table UUID
    column_to_table_id = {}        # column UUID -> table UUID
    column_phys = {}               # column UUID -> physical name (FK 매핑 표시용)
    fk_specs = []                  # (child_table_uuid, fk_name, parent_pk_group_uuid, [child_col_uuids], [parent_col_uuids])

    for tbl in root.iter():
        if ln(tbl.tag) != "tables":
            continue
        t_uuid = tbl.attrib.get("UUID")
        cols = []
        pk_col_ids = []
        index_groups = {}          # index group UUID -> {name, cols[]}
        fk_groups = {}             # fk group UUID -> {name, parent_pk_group, child_cols[], parent_cols[]}

        # columnGroups 먼저 스캔(이름/구성 메타)
        for ch in list(tbl):
            if ln(ch.tag) != "columnGroups":
                continue
            ty = ch.attrib.get(XSI_TYPE, "")
            gid = ch.attrib.get("UUID")
            if ty.endswith("PrimaryKeyColumnGroup"):
                pkgroup_to_table_id[gid] = t_uuid
            elif ty.endswith("ForeignKeyColumnGroup"):
                fk_groups[gid] = {
                    "name": ch.attrib.get("physicalName"),
                    "parent_pk_group": ch.attrib.get("parentColumnGroup"),
                    "child_cols": [], "parent_cols": [],
                }
            elif ty.endswith("InversionEntryColumnGroup"):
                index_groups[gid] = {"name": ch.attrib.get("physicalName"),
                                     "unique": False, "cols": []}

        # columns 스캔
        for col in list(tbl):
            if ln(col.tag) != "columns":
                continue
            c_uuid = col.attrib.get("UUID")
            column_to_table_id[c_uuid] = t_uuid
            phys = col.attrib.get("physicalName")
            column_phys[c_uuid] = phys
            dom = col.attrib.get("domain")
            datatype = resolve_type(dom)
            sensitive = is_sensitive(dom)
            is_pk = False
            for mem in col:
                if ln(mem.tag) != "memberships":
                    continue
                for v in mem:
                    vty = v.attrib.get(XSI_TYPE, "")
                    grp = v.attrib.get("group")
                    if vty.endswith("PrimaryKeyMembership"):
                        is_pk = True
                    elif vty.endswith("ColumnReference") and grp in fk_groups:
                        fk_groups[grp]["child_cols"].append(c_uuid)
                        fk_groups[grp]["parent_cols"].append(v.attrib.get("parentColumn"))
                    elif vty.endswith("InversionEntryMembership") and grp in index_groups:
                        index_groups[grp]["cols"].append(c_uuid)
            if is_pk:
                pk_col_ids.append(c_uuid)
            cols.append({
                "id": c_uuid,
                "logicalName": col.attrib.get("logicalName"),
                "physicalName": phys,
                "dataType": datatype,
                "domainName": domain_name(dom),
                "nullable": col.attrib.get("notNull", "FALSE").upper() != "TRUE",
                "primaryKey": is_pk,
                "comment": col.attrib.get("comment"),
                "sensitive": sensitive,
            })

        for gid, g in fk_groups.items():
            fk_specs.append((t_uuid, g["name"], g["parent_pk_group"],
                             g["child_cols"], g["parent_cols"]))

        tables_out.append({
            "id": t_uuid,
            "schema": schema_name,
            "logicalName": tbl.attrib.get("logicalName"),
            "physicalName": tbl.attrib.get("physicalName"),
            "comment": tbl.attrib.get("comment"),
            "columns": cols,
            "primaryKeyColumnIds": pk_col_ids,
            "indexes": [
                {"id": gid, "name": g["name"], "unique": g["unique"], "columnIds": g["cols"]}
                for gid, g in index_groups.items() if g["cols"]
            ],
        })

    # 2차 패스: FK → relationships (parent PK 그룹 → 소속 테이블)
    relationships = []
    for child_tid, fkname, parent_pk_group, child_cols, parent_cols in fk_specs:
        parent_tid = pkgroup_to_table_id.get(parent_pk_group)
        relationships.append({
            "id": "rel_" + (fkname or _uuid.uuid4().hex[:8]),
            "name": fkname,
            "parentTableId": parent_tid,
            "childTableId": child_tid,
            "onDelete": "RESTRICT",
            "onUpdate": "NO_ACTION",
            "columnMappings": [
                {"parentColumnId": p, "childColumnId": c}
                for c, p in zip(child_cols, parent_cols)
            ],
        })

    # 업무영역(선택)
    business_areas = []
    for ba in root.iter():
        if ln(ba.tag) == "businessAreas":
            business_areas.append({
                "id": ba.attrib.get("UUID"),
                "logicalName": ba.attrib.get("logicalName"),
                "physicalName": ba.attrib.get("physicalName"),
            })

    return {
        "formatVersion": "1.0",
        "meta": {
            "name": schema_name or "Imported Model",
            "dialect": "postgresql",
            "source": "exerd-import",
            "exerdProductId": doc_attr.get("productId"),
            "exerdDatabaseVersion": doc_attr.get("databaseVersion"),
            "importedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        },
        "tables": tables_out,
        "relationships": relationships,
        "businessAreas": business_areas,
    }


# ---------------------------------------------------------------------------
# 4) (선택) DbmModel → PostgreSQL DDL  ※ 검토용. 운영 반영 전 리뷰 필수.
# ---------------------------------------------------------------------------
def to_ddl(model: dict) -> str:
    out = []
    by_id = {t["id"]: t for t in model["tables"]}
    for t in model["tables"]:
        schema = (t.get("schema") + ".") if t.get("schema") else ""
        out.append(f'-- {t.get("logicalName")}')
        out.append(f'CREATE TABLE {schema}{t["physicalName"]} (')
        lines = []
        for c in t["columns"]:
            nn = "" if c["nullable"] else " NOT NULL"
            lines.append(f'    {c["physicalName"]} {c["dataType"]}{nn}')
        pk = [next(col["physicalName"] for col in t["columns"] if col["id"] == cid)
              for cid in t.get("primaryKeyColumnIds", [])]
        if pk:
            lines.append(f'    CONSTRAINT pk_{t["physicalName"].lower()} PRIMARY KEY ({", ".join(pk)})')
        out.append(",\n".join(lines))
        out.append(");")
        for c in t["columns"]:
            if c.get("comment"):
                cmt = c["comment"].replace("'", "''")
                out.append(f"COMMENT ON COLUMN {schema}{t['physicalName']}.{c['physicalName']} IS '{cmt}';")
        out.append("")
    # FK는 모든 테이블 생성 후 일괄
    for r in model["relationships"]:
        parent = by_id.get(r["parentTableId"]); child = by_id.get(r["childTableId"])
        if not parent or not child or not r["columnMappings"]:
            continue
        cmap = {col["id"]: col["physicalName"] for col in child["columns"]}
        pmap = {col["id"]: col["physicalName"] for col in parent["columns"]}
        ccols = [cmap.get(m["childColumnId"]) for m in r["columnMappings"]]
        pcols = [pmap.get(m["parentColumnId"]) for m in r["columnMappings"]]
        if any(x is None for x in ccols + pcols):
            continue
        out.append(
            f'ALTER TABLE {child["physicalName"]} ADD CONSTRAINT {r["name"]} '
            f'FOREIGN KEY ({", ".join(ccols)}) '
            f'REFERENCES {parent["physicalName"]} ({", ".join(pcols)}) '
            f'ON DELETE {r["onDelete"]} ON UPDATE {r["onUpdate"]};'
        )
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="eXERD(.exerd) → DBM 모델(.dbm.json) 변환")
    ap.add_argument("input")
    ap.add_argument("-o", "--output")
    ap.add_argument("--ddl")
    args = ap.parse_args()

    xml_bytes = extract_xml_content(args.input)
    model = convert(xml_bytes)

    out_path = args.output or (args.input.rsplit(".", 1)[0] + ".dbm.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(model, f, ensure_ascii=False, indent=2)

    n_sensitive = sum(1 for t in model["tables"] for c in t["columns"] if c["sensitive"])
    print(f"[OK] 모델 변환 완료: {out_path}")
    print(f"     테이블 {len(model['tables'])}개, "
          f"컬럼 {sum(len(t['columns']) for t in model['tables'])}개, "
          f"관계 {len(model['relationships'])}개, "
          f"민감컬럼(자동표시) {n_sensitive}개")
    if args.ddl:
        with open(args.ddl, "w", encoding="utf-8") as f:
            f.write(to_ddl(model))
        print(f"[OK] DDL(검토용) 생성: {args.ddl}")
        print("     ※ AI 보조 산출물입니다. 운영 반영 전 코드 리뷰·검증이 필요합니다.")


if __name__ == "__main__":
    main()

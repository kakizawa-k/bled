# -*- coding: utf-8 -*-
"""messages.py -- 検査が出す文の、英語の表。検査 (check_contract・check_figure・check_inherit・conform) の出す文は、
元は日本語で、細かい値 (名前・数) を含む。コマンドは、英語を主にする為に、規則の番号ごとの英語の見出しを前に付け、
元の文 (値を含む) を後ろに添える。BLED_LANG=ja の時は、元の文だけ。"""
from __future__ import annotations

from bled.i18n import t
from bled.fixes import FIX, CONFORM_FIX

CODES = {
    # contract (S = semantic, J = schema shape)
    "J": "contract does not match the schema",
    "S01": "contract kind and trigger type do not fit",
    "S02": "an http operation cannot carry job fields",
    "S03": "duplicate input field",
    "S04": "there must be exactly one identity gate",
    "S05": "operator gate scope step is invalid",
    "S06": "an argument refers to an expression that does not exist",
    "S07": "an argument refers to a column that does not exist",
    "S08": "argument source expression is not declared in after / after_any",
    "S09": "an expression lists itself as required before it",
    "S10": "an argument refers to an input field that does not exist",
    "S11": "a row-addressing argument of a write or audit expression is left to the mouth",
    "S12": "scope is not allowed for this identity gate",
    "S13": "scope marker is missing from the statement (or the scope is wrong for it)",
    "S14": "a read expression writes",
    "S15": "statement is empty or has a wrong head",
    "S16": "declared tables and the tables in the statement differ",
    "S17": "declared authorization part is missing from the statement",
    "S18": "audit kind is not fixed in the statement (or a read expression has audit fields)",
    "S20": "success branch of a write that needs an audit must name the audit",
    "S21": "events must be given exactly for sse outputs",
    "S22": "no expression that enqueues to the outbox",
    "S23": "no expression that enqueues the job",
    "S24": "idempotency mode does not fit the operation kind",
    "S25": "no-body input has required or max_bytes set",
    "S26": "an unknown marker points nowhere",
    "S27": "acceptance revision is newer than the contract revision",
    "S29": "a text is not used by any branch",
    "S30": "read and write operations are one transaction per request (tx must be 1)",
    "S31": "success branch status must be a single code",
    "S32": "gate enforcement is inconsistent between the contract and the statement",
    "S35": "a write expression does not say which roles may call it",
    "S36": "a write expression's roles differ from the roles of the role gates it enforces",
    "S37": "the roles named in an expression's statement differ from the contract's role gates",
    "S38": "a read expression's select names differ from its cols",
    "S39": "a gate branch's audit differs from the audit the frame writes",
    "S40": "the expression numbers differ from expr_base + slot - 1",
    "S33": "target-tenant expression has no row-addressing argument from the scope input field",
    "S34": "pass null as {\"null\": true}",
    # flow (F)
    "F01": "unknown items remain", "F02": "expression number band is not assigned", "F03": "block is not decided",
    "F04": "gate merge behaviour is unconfirmed", "F05": "an untranslated branch remains",
    "F10": "unreachable step", "F11": "a path ends without end or fail", "F12": "a value is used before it is defined",
    "F20": "the flow calls an expression that is not in the contract (or with the wrong kind)",
    "F21": "wrong number of arguments for an expression", "F22": "argument source differs between contract and flow",
    "F23": "column type count differs from the expression's columns", "F24": "an expression is called before the one it requires",
    "F25": "expression called more often than max_calls", "F26": "the flow never calls a contract expression",
    "F30": "the flow refers to a gate or branch that is not in the contract", "F31": "a contract gate branch has no gate step in the flow",
    "F32": "an expression is called before its gate", "F33": "a path succeeds without passing a gate",
    "F34": "an expression after an untranslated branch is not listed in must / may",
    "F35": "a write was called but a success path does not call the audit expression",
    "F36": "the flow uses a part the contract does not declare", "F37": "the flow uses an outbox destination the contract does not declare",
    "F38": "an authorization step depends on an input value", "F40": "fail message and contract text do not fit",
    "F41": "input field is not in the contract", "F43": "call of a procedure that is not in the flow",
    "F44": "step is only allowed at the top of main", "F45": "authz / gate step is misplaced or incomplete",
    "F46": "break / continue outside a loop", "F47": "reraise outside a catch", "F48": "success status must be a single code",
    "F50": "duplicate declaration id",
    "F51": "the success end's value differs from the contract's output shape",
    "F52": "a column read from a row is not in that expression's cols",
    "F53": "a write result is read by a name other than rowcount",
    # inheritance rules (N)
    "N01a": "an audit failure is swallowed", "N01b": "a failure is swallowed and the flow goes on",
    "N02a": "a row-addressed write result is not checked before a success audit", "N02b": "write row count is missing from the success audit",
    "N02x": "write row count cannot be carried to the audit", "N02c": "write result is not checked and the not-found ending is unclear",
    "N03": "success audit is written before the gate", "N04": "the flow does not check the input range the contract states",
    "N04p": "the flow cannot check the pattern the contract states", "N05": "a path wrote but succeeds without an audit",
    "N06a": "authorization check inside the flow instead of a gate", "N06c": "row-dependent authorization check inside the flow",
    "N06b": "a gate is declared but never refuses in the flow", "N07": "an input value changes the target of an authorization check",
    "N08a": "tenant boundary is missing from the statement", "N08b": "tenant boundary is compared inside the mouth",
    "N08c": "tenant boundary is compared inside the mouth (cannot be removed mechanically)",
    "N09a": "a step always ends in a 500", "N09b": "a path reads a null column and ends in a 500",
    "N10a": "unreachable step", "N10b": "a procedure is never called", "N10c": "a value is set but never read",
    "N10d": "a text is not used", "N11": "a commit marker in the middle of the flow", "N12": "audit target id is not a row id",
    "N12x": "write argument is a value made by the mouth", "N16": "an empty if (a branch may have been dropped in translation)",
    "N13": "gate and the statement's authorization condition disagree", "N15": "row owner is checked only in the mouth",
    "N15x": "row owner is checked only in the mouth (cannot be fixed mechanically)",
    # conform
    "conform": "mouth binary does not match the contract and flow",
}

CONFORM = [
    ("頭の指紋", "header fingerprint (SHA-256) does not match the content"),
    ("口の binary が読めない", "mouth binary cannot be read"),
    ("口の式の表の番号", "an expression number in the mouth's table is not a contract expression"),
    ("口の式の表の", "an expression in the mouth's table is not in the contract"),
    ("の引数の数", "argument count of an expression differs between the mouth and the contract"),
    ("経路の method", "route method differs between the mouth and the contract"),
    ("口が比べる経路の文字列", "the mouth compares a route string that is not in the contract"),
    ("経路の固定の部分を比べていない", "the mouth does not compare the fixed part of the route"),
    ("操作の手続きが、呼ばれていない", "the entry does not call the operation procedure"),
    ("binary にだけ在る道", "paths exist only in the binary / only in the contract and flow"),
    ("呼ぶ手続きの数", "the number of called procedures differs"),
    ("読めない形", "this check does not model this form yet, so the mouth is refused (not passed)"),
    ("道の上限", "the number of paths is over the budget of this check, so the mouth is refused (not passed)"),
]


import re

# 値を含む文の英訳 (実際に出る文から先に)。(正規表現, 英文の型)。{1} {2} … は、正規表現の群。
PATTERNS = [
    (r'^読む式 (\S+) の select の (\d+) 番目の列に名前が無い \(as で名前を付ける\)$', 'column {2} of the select list of read expression {1} has no name (give it one with as)'),
    (r'^読む式 (\S+) の select の列の名前 (\[.*\]) が、cols (\[.*\]) と違う$', 'the select list of read expression {1} names {2}, but cols says {3}'),
    (r'^門 (\S+) の枝の監査 (\S+) が、枠が書く監査 (\S+) \(共通の表の門の種類 (\S+)\) と違う$', 'the branch of gate {1} says audit {2}, but the frame writes {3} (common table, gate kind {4})'),
    (r'^式の番号の帯 expr_base が整数でない \((.*)\)$', 'expr_base is not an integer ({1})'),
    (r'^番号の表 (.*) が、契約の expr_base \+ slot - 1 (.*) と違う$', 'the expression numbers {1} differ from expr_base + slot - 1 {2}'),
    (r'^成功の枝 (\S+) に、応答の形 \(out\) が無い$', 'success branch {1} has no output shape (out)'),
    (r'^応答の形 (\S+) は空 \(media: empty\) なのに、end が値を返す$', 'output {1} is empty (media: empty), but the end returns a value'),
    (r'^成功の end の値の鍵が、検査で決まらない \(定数の鍵の dict か、書く式の結果にする\)$', "the keys of the success end's value cannot be determined (return a dict with constant keys, or a write result)"),
    (r'^end が返す鍵 (\[.*\]) が、応答の形 (\S+) の欄 (\[.*\]) と違う \(open: (\S+)\)$', 'the end returns keys {1}, but output {2} has fields {3} (open: {4})'),
    (r'^end が欄 (\S+) に null を返すが、応答の形は nullable: false$', 'the end returns null for field {1}, but the output says nullable: false'),
    (r'^end が欄 (\S+) に返す値の型 (\S+) が、応答の形の型 (\S+) と違う$', 'the end returns type {2} for field {1}, but the output says {3}'),
    (r'^式 (\S+) の行から読む列 (\S+) が、その式の cols (\[.*\]) に無い$', 'column {2} read from a row of expression {1} is not in its cols {3}'),
    (r'^書く式 (\S+) の結果から読む名前 (\S+) は、在るのは rowcount だけ$', 'the result of write expression {1} is read as {2}; it has only rowcount'),
    (r'^式 (\S+) の列の型 (\[.*\]) が、契約の col_types (\[.*\]) と違う$', "the flow reads expression {1} with column types {2}, but the contract's col_types is {3}"),
    (r'^身元の門の枝 (\S+) は、枠が必ず作るのに、契約は built: (\S+)$', 'identity gate branch {1} is always made by the frame, but the contract says built: {2}'),
    (r"^図が呼ぶ式 (\S+) が、契約に無い$", "the flow calls expression {1}, which is not in the contract"),
    (r"^式 (\S+) の引数は (\d+) 個だが、図は (\d+) 個を渡す$", "expression {1} takes {2} argument(s) but the flow passes {3}"),
    (r"^式 (\S+) の引数 (\S+) の出どころ: 契約は (.*)・図は (.*)$", "argument {2} of expression {1}: the contract says {3}, the flow gives {4}"),
    (r"^書く式を呼んだのに、監査 (.*) を書く式を呼ばずに成功で終わる道が在る$", "a write was called, but a path ends in success without calling the audit expression {1}"),
    (r"^契約の門の枝 (\S+) が、図に無い \(門 (\S+) の段が無い\)$", "gate branch {1} of the contract has no gate step for {2} in the flow"),
    (r"^契約の枝 (\S+) が、図に終わりとして無い$", "contract branch {1} does not appear in the flow as an ending"),
    (r"^図の門 (\S+) が、契約に無い$", "the flow uses gate {1}, which is not in the contract"),
    (r"^入力の欄 (\S+) が、契約 \(path・query\) に無い$", "input field {1} is not in the contract (path / query)"),
    (r"^値 (\S+) を、定義の前に使う.*$", "value {1} is used before it is defined"),
    (r"^読む型・書く型は 1 要求 = 1 transaction \(tx は 1 だけ\)$", "a read or write operation is one transaction per request (tx must be 1)"),
    (r"^範囲 (\S+) の印 (\S+) が、式の文に無い$", "the marker {2} for scope {1} is missing from the statement"),
    (r"^宣言した表 (\S+) が、式の文に無い$", "declared table {1} is not in the statement"),
    (r"^監査の種類 (\S+) の category / action が、式の文に固定で書かれていない$", "category / action of audit kind {1} are not written as fixed values in the statement"),
    (r"^式 (\S+) が無い$", "expression {1} does not exist"),
    (r"^文字列 '(.*)' が形 (.*) に合わない$", "string '{1}' does not match the pattern {2}"),
    (r"^(?:文字列|鍵) (.*) に、制御の字 \(改行・NUL 等\) が在る$", "the text {1} contains a control character (a line break, a tab, NUL ...): remove it"),
    (r"^(?:文字列|鍵) (.*) に、前後に空白が在る$", "the text {1} has white space at its start or end: remove it"),
    (r"^式 (\S+) の文が名指す役 (\[.*\]) が、契約の役の門の roles (\[.*\]) と違う$", "the statement of expression {1} names roles {2}, but the contract's role gates allow {3}"),
    (r"^書く式 (\S+) の roles (\[.*\]) が、従う役の門の roles (\[.*\]) と違う$", "write expression {1} has roles {2}, but the role gates it enforces allow {3}"),
    (r"^書く式 (\S+) に roles \(この式を呼んでよい役\) が無い。直し方: .*$", "write expression {1} has no roles (the roles allowed to call it). Fix: write in roles the roles that may call this expression, taken from the roles of the role gate"),
    (r"^経路 '(.*)' の形が違う。直し方: .*\(例: '(.*)'\)$", "the path '{1}' is not in the allowed shape. Fix: start with / and make each part between slashes either a name (letters, digits, . _ ~ -) or one {argument}; no trailing /, no //, no characters around an {argument} (for example '{2}')"),
    (r"^式 (\S+) の引数の数: 口の表 (\d+)・契約 (\d+)$", "argument count of expression {1}: mouth table {2}, contract {3}"),
    (r"^口の式の表の番号 (\d+) が、契約のどの式でもない$", "expression number {1} in the mouth's table is not any contract expression"),
    (r"^経路の method: 口 (.*)・契約 (.*)$", "route method: mouth {1}, contract {2}"),
    (r"^口が比べる経路の文字列 (.*) が、契約の経路 (.*) の固定の部分に無い$", "the mouth compares the route string {1}, which is not in the fixed part of the contract route {2}"),
    (r"^手続き (.*): binary にだけ在る道 (\d+) 本・契約と図にだけ在る道 (\d+) 本$", "procedure {1}: {2} path(s) only in the binary, {3} path(s) only in the contract and flow"),
    (r"^頭の指紋 \(SHA-256\) が、中身と合わない$", "the header fingerprint (SHA-256) does not match the content"),
    (r"^口の binary が読めない: (.*)$", "the mouth binary cannot be read: {1}"),
    (r"^契約の経路の固定の部分 (.*) を、口が比べていない$", "the mouth does not compare the fixed route part {1}"),
    (r"^binary の式の表に、契約から作った許可の表に無い式 (.*)・引数の数が違う式 (.*)$", "the binary's expression table has expressions {1} that are not in the allow table made from the contract, and expressions {2} with a wrong argument count"),
    (r"^式の番号の表に、契約に無い式 (.*)$", "the expression-number table has expressions {1} that are not in the contract"),
    (r"^契約の門 (\S+) \((\S+)\) の段が、流れの部分に (\d+) 個 \(1 個でなければならない\)$", "contract gate {1} ({2}) has {3} step(s) in the flow (must be exactly 1)"),
    (r"^書く式 (\S+) の結果 \(書いた行数\) を見ずに進み、後で成功の監査を書く$", "the result (row count) of write expression {1} is not checked, and a success audit is written later"),
    (r"^書く式 (\S+) は、行を指さない.*$", "write expression {1} does not address a row (0 rows is fine), yet a success audit follows without the row count in it"),
    (r"^式 (\S+) は (\S+) を読み書きするが、文に tenant の条件 \(bled.tenant\(\)\) が無い$", "expression {1} reads or writes {2}, but its statement has no tenant condition (bled.tenant())"),
    (r"^契約の式 (\S+) を、図はどこでも呼ばない$", "the flow never calls contract expression {1}"),
    (r"^図の終わりの枝 (\S+) が、契約に無い$", "the flow ends in branch {1}, which is not in the contract"),
    (r"^枝 (\S+) の必ず呼ぶ式 (\S+) を、この道は必ずは呼ばない$", "branch {1}: this path does not always call expression {2}, which the branch must call"),
    (r"^枝 (\S+) の道が、枝の must / may に無い式 (\S+) を呼ぶ$", "branch {1}: the path calls expression {2}, which is in neither must nor may of the branch"),
    (r"^式 (\S+) は (\S+) の後でしか呼べないが、この道は (\S+) を必ずは呼んでいない$", "expression {1} can only be called after {2}, but this path does not always call {3}"),
    (r"^門 (\S+) を通る前に、式 (\S+) を呼ぶ$", "expression {2} is called before gate {1}"),
    (r"^門 (\S+) を通らずに、成功で終わる道が在る$", "a path ends in success without passing gate {1}"),
    (r"^枠 (\S+) は、身元の門が login の操作だけ$", "frame {1} only fits operations whose identity gate is login"),
    (r"^\(i-門\) 契約の門 (\S+) を、流れの門の段が持たない$", "(i-gate) the flow has no gate step for contract gate {1}"),
    (r"^\(i-前\) 監査の式 (\S+) を呼ぶ道が、その前に、式 (\S+) を呼んでいない$", "(i-before) a path calls audit expression {1} without calling expression {2} before it"),
    (r"^\(ii\) 成功で終わる道が、書く式 (\S+) の後に、監査 (\S+) を残していない$", "(ii) a successful path leaves no audit {2} after write expression {1}"),
    (r"^\(ii-枝\) 成功で終わる道が、成功の枝の監査 (\S+) を残していない$", "(ii-branch) a successful path leaves no audit {1} named by the success branch"),
    (r"^\(i-行\) 監査の式 (\S+) を呼ぶ道が、式 (\S+) が行を返した \(書いた\) 事を確かめていない$", "(i-row) a path calls audit expression {1} without checking that expression {2} returned a row (wrote)"),
    (r"^口の式の表に無い番号 (\d+) を呼ぶ$", "the mouth calls expression number {1}, which is not in its expression table"),
    (r"^binary にだけ在る道 \(頭から (\d+) 個は合う\)。ここで違う: (.*)$", "a path only in the binary (the first {1} steps agree). First difference: {2}"),
    (r"^契約と図にだけ在る道 \(頭から (\d+) 個は合う\)。ここで違う: (.*)$", "a path only in the contract and flow (the first {1} steps agree). First difference: {2}"),
    (r"^oneOf のどれか 1 つに合わない \(合った数 0\)(.*)$", "matches none of the allowed shapes{1}"),
    (r"^値が '(.*)' でない$", "the value is not '{1}'"),
    (r"^欄 (\S+) が無い$", "field {1} is missing"),
]
PATTERNS = [x for x in PATTERNS if not x[0].startswith("^手続き (.*): binary")]
PATTERNS[:0] = [
    (r"^定数の型 (.*)$", "the emitter cannot write a constant of type {1}: use a string, number, boolean or null"),
    (r"^この出し手が持たない式の種類 (.*)$", "the emitter does not support the expression kind {1}: use the kinds the sample flows use"),
    (r"^整数でない範囲 (.*)$", "a range bound is not an integer: {1}: write whole numbers in min and max"),
    (r"^本文の欄の min・max・enum・pattern は、まだ出せない \(長さだけ\): (.*)$", "body field {1}: min, max, enum and pattern are not supported yet (length only): remove them from this field"),
    (r"^この出し手が持たない門の種類 (.*)$", "the emitter does not support the gate kind {1}: use login or role"),
    (r"^この出し手が持つ分かれは、== か != か not の if だけ$", "the emitter supports only if with ==, != or not: rewrite the condition"),
    (r"^この出し手が持たない段 (.*)$", "the emitter does not support the step {1}: use the steps the sample flows use"),
    (r"^この出し手が持たない門の種類 \(login・role だけ\)$", "the emitter supports only the gate kinds login and role"),
    (r"^口の data (\d+) byte > (\d+) \(定数が多すぎる\)$", "the mouth's data is {1} bytes, over the limit {2} (too many constants): split the operation or shorten the texts"),
    (r"^領域が足りない \(data (\d+) byte\)$", "not enough memory area for the mouth (data {1} bytes): split the operation"),
    (r"^header の名前 (.*) は、小文字の英数と - で 24 byte まで$", "header name {1} must be lowercase letters, digits and - , at most 24 bytes"),
    (r"^券と冪等の鍵の header の名前が同じ$", "the ticket header and the idempotency-key header must have different names"),
    (r"^券・冪等の鍵の header の名前が、実行系が使う名前と重なる: (.*)$", "the ticket / idempotency-key header names collide with names the runtime uses: {1}"),
    (r"^lib の検証が通らない: (.*)$", "the shared library does not pass the verifier: {1}"),
    (r"^port (\d+) は既に待ち受けている$", "port {1} is already listening"),
    (r"^流れの部分の門の段 (\S+) が、契約の権限を見る門に無い$", "the flow has a gate step {1} that is not a permission gate of the contract"),
    (r"^権限の事実の段 \(authz\) が (\d+) 個 \(1 個でなければならない\)$", "the flow has {1} authz steps (must be exactly 1)"),
    (r"^契約に権限を見る門が無いのに、authz の段が在る$", "the contract has no permission gate, but the flow has an authz step"),
    (r"^入力の検査の枝の状態 code が、土台の返す (.*) と違う: (.*)$", "the status codes of the input-check branches differ from what the base returns ({1}): {2}"),
    (r"^式 (\S+) の列の名前が、呼ぶ所ごとに違う$", "expression {1} is called with different column names in different places: use one set of names"),
    (r"^式 (\S+) の列の数が、契約と図で違う$", "expression {1} has a different number of columns in the contract and in the flow"),
    (r"^監査の種類 \(category・action\) が定数でない: 契約の式に固定できない$", "the audit kind (category, action) is not a constant, so it cannot be fixed in the contract's expression"),
    (r"^図に落とせない式の種類 (.*)$", "the expression kind {1} cannot be written as a flow"),
    (r"^図に落とせない段の種類 (.*)$", "the step kind {1} cannot be written as a flow"),
    (r"^知らない式の種類 (.*)$", "unknown expression kind {1}"),
    (r"^知らない段 (.*)$", "unknown step {1}"),
    (r"^口の出し手が知らない門の種類 (.*)$", "the emitter does not know the gate kind {1}"),
    (r"^\(i-門\) 監査の式 (\S+) を呼ぶ道が、門 (\S+) を通っていない$", "(i-gate) a path calls audit expression {1} without passing gate {2}"),
    (r"^契約が宣言していない仕事 (\S+) を、図が積む$", "the flow enqueues job {1}, which the contract does not declare"),
    (r"^effect: none \(書かない成功\) と宣言した枝が、書く式を呼ぶ$", "a branch declared `effect: none` (a success that writes nothing) calls a write expression"),
    (r"^書く型の成功の枝は、書く式を呼ぶか、effect: none \(書かない成功\) と宣言するか、のどちらか$", "a success branch of a write operation must either call a write expression or declare `effect: none`"),
    (r"^na は読む型だけ・読む型は na だけ$", "mode `na` is for read operations only, and read operations must use `na`"),
    (r"^手続き (.*): binary にだけ在る道 (\d+) 本・契約と図にだけ在る道 (\d+) 本$", "procedure {1}: {2} path(s) only in the binary, {3} path(s) only in the contract and flow"),
]
_PAT = [(re.compile(a), b) for a, b in PATTERNS]

# 文の中に残る日本語の小片の英訳 (値に混ざる語・JSON schema の検査の文)。長い物から先に当てる。
_PHR = [
    (r"\(操作の本体\)", "(the operation body)"),
    (r"口が作った値", "a value made by the mouth"),
    (r"\(終わり\)", "(end)"),
    (r"こちら ", "this path: "),
    (r" / 相手 ", " / closest path on the other side: "),
    (r"定数 ", "constant "),
    (r"値が '(.*?)' でない", r"the value is not '\1'"),
    (r"知らない欄 (\S+)", r"unknown field \1"),
    (r"欄 (\S+) が無い", r"field \1 is missing"),
    (r"\(書かない成功\)", "(a success that writes nothing)"),
    (r"印が BLEX でない", "the magic bytes are not BLEX (this is not a mouth binary)"),
    (r"全長が、頭の宣言と合わない", "the total length differs from the length in the header"),
    (r"定義に無い命令 (\S+)", r"undefined instruction \1"),
    (r"operand が、命令の列の外", "operand runs past the end of the instructions"),
]
_PHR = [(re.compile(a), b) for a, b in _PHR]


def _phr(text):
    for rx, b in _PHR:
        text = rx.sub(b, text)
    return text


_STAGE = re.compile(r"^([A-Z][0-9a-z]*|J) (\S+)(?: (.*))?$")


def localize_stage(msg):
    """検査の束が持つ 1 段の文 (「CODE 場所 文」の形、または文だけ) を英語に。"""
    m = _STAGE.match(msg.strip())
    if m and (m.group(1) in CODES):
        code, where, rest = m.group(1), m.group(2), m.group(3) or ""
        return with_fix(code, "%s %s: %s" % (code, where, localize(code, rest) if rest else CODES[code]))
    out = localize_conform(msg.strip())
    if "[fix:" not in out:
        out += _last_fix(out)
    return out


def _last_fix(text):
    """a fix for the messages that carry no rule code (a checker stopped on a name or a step it did not find)"""
    if text.startswith("a name is not found"):
        return t("  [fix: declare that name in the contract (exprs or input.fields), or correct it in the flow or the mouth; `bled flow check` lists such names]", "")
    if text.startswith("StopIteration"):
        return t("  [fix: the checker found no step where it expected one: run `bled contract check` and `bled flow check` on these files first and fix what they report]", "")
    return t("  [fix: run `bled contract check` and `bled flow check` on the contract and the flow, then `bled emit` again]", "")


def translate(jp):
    """値を含む文を英語に。型が無ければ None。"""
    for rx, en in _PAT:
        m = rx.match(jp.strip())
        if m:
            out = en
            for i, g in enumerate(m.groups(), 1):
                out = out.replace("{%d}" % i, _phr(g))
            return out
    return None


def localize(code, jp):
    """検査の 1 件の文。英語の見出し + 元の文 (BLED_LANG=ja なら元の文だけ)。"""
    en = translate(jp)
    if en is not None:
        return t(en, jp)
    head = CODES.get(code)
    if head is None:
        return jp
    return t("%s | %s" % (head, _phr(jp)), jp)


def localize_conform(line):
    en = translate(line)
    if en is None:
        for key, e2 in CONFORM:
            if key in line:
                en = "%s | %s" % (e2, _phr(line))
                break
    if en is None:
        return line
    return t("%s  [fix: %s]" % (en, CONFORM_FIX), line)


# 図の形 (wf_form)・全体の図の 4 つの決まり (wf_rules)・判 (seal) の文。「見出し: 値」の形は、見出しだけを訳す。
_HEAD = [
    ("図が無い", "figure is missing"), ("form / figure の印が違う", "the form / figure marker is wrong"),
    ("未知の要素の型", "unknown element type"), ("id が無い", "element has no id"), ("id の重なり", "duplicate id"), ("組織図の根 (親の無い塊) が 1 つでない", "the org figure does not have exactly one root (a block without a parent)"),
    ("id が keys と合わない", "the id is not the one its keys give (the id of an element is made from its keys)"), ("keys の値が、空でない文字列でない", "a value in keys is not a non-empty string"),
    ("keys の欄が違う", "the keys fields are wrong"), ("keys の参照切れ", "a key refers to nothing"),
    ("fields が無い", "fields are missing"), ("欄の欠け", "a field is missing"), ("未知の欄", "unknown field"),
    ("欄が {v, src} でない", "a field is not {v, src}"), ("出どころの値が違う", "the source value is wrong"),
    ("規則名が無い", "the rule name is missing"), ("候補の印が無い", "the candidate marker is missing"),
    ("宣言に候補の印", "a declaration carries a candidate marker"), ("判を押した人の記録が無い", "the record of who approved it is missing"),
    ("空の欄の形が違う", "the shape of the empty field is wrong"), ("参照切れ", "reference to nothing"),
    ("葉でない塊に入っている", "the operation is in a block that is not a leaf"), ("集合が整っていない (重複か順序)", "the set is not well formed (duplicates or order)"),
    ("集合が小さい", "the set is too small"), ("塊が組織図に無い", "block is not in the org figure"), ("葉でない塊", "block is not a leaf"),
    ("契約の入口が図に無い", "the contract's entry is not in the org figure"), ("関係図に無い表", "table is not in the relation figure"),
    ("外の相手の一覧に無い宛先", "destination is not in the list of outside parties"), ("依存関係図に無い仕事", "job is not in the dependency figure"),
    ("契約の入口が組織図に無い", "the contract's entry is not in the org figure"), ("組織図の口に、契約が無い", "an operation of the org figure has no contract"),
    ("関係図の表を、どの契約も使わない", "no contract uses this table of the relation figure"),
    ("書いてよいと言う link を、どの契約も使わない", "no contract uses this write link of the relation figure"),
    ("読んでよいと言う link を、どの契約も使わない", "no contract uses this read link of the relation figure"),
    ("外の相手を、どの契約も呼ばない", "no contract calls this outside party of the correlation figure"),
    ("依存関係図の仕事を、どの契約も積まない", "no contract enqueues this job of the dependency figure"),
    ("仕事の鎖に輪", "the job chain has a loop"), ("図に無い鎖の辺", "chain edge is not in the dependency figure"),
]
_HEAD_RX = [(re.compile(r"^(" + re.escape(a) + r")( \(.*?\))?: (.*)$"), b) for a, b in _HEAD]
_HEAD_RX.append((re.compile(r"^(型が違う)( \(.*?\))?: (.*)$"), "wrong type"))
_HEAD_RX.append((re.compile(r"^(持ってはいけない鍵)( \(.*?\))?: (.*)$"), "a key that must not be present"))
_HEAD_RX.append((re.compile(r"^(\S+ に無い)()(: .*)$"), "not found there"))

_MISC = [
    (r"^(?:R\d\w* )?組織図の口に、契約が無い: (.*)$", "the org figure lists operation {1}, but no contract was given for it  [fix: pass its contract to `figures check`, or remove the operation from the org figure]"),
    (r"^封の file が読めない: (.*)$", "a seal file cannot be read: {1}"),
    (r"^封の記録 \(MANIFEST\) が無い \(押し直す\)$", "the seal manifest is missing: seal again"),
    (r"^封の記録の署名が合わない$", "the signature of the seal manifest does not match"),
    (r"^封の記録が読めない$", "the seal manifest cannot be read"),
    (r"^store の file が封の後で変わった: 書き換え (.*)・消えた (.*)・足された (.*)$", "store files changed after the seal: changed {1}, missing {2}, added {3}"),
    (r"^判が無い・形が違う$", "no seal, or the seal has the wrong shape"),
    (r"^依存関係図が、仕事の鎖の輪を許している \(no_cycle が真でない\)$", "the dependency figure allows loops in the job chain (no_cycle is not true)"),
    (r"^署名が合わない$", "the signature does not match"),
    (r"^版 (\d+) が床 \(判の中 (\d+)・実行 file の中 (\d+)\) より古い$", "version {1} is older than the floor (in the seal {2}, in the executable {3})"),
    (r"^束の SHA-256 が判と違う$", "the bundle's SHA-256 differs from the one in the seal"),
    (r"^lib の SHA-256 が判と違う$", "the library's SHA-256 differs from the one in the seal"),
    (r"^検査を通らない口が在る: (.*)$", "a mouth does not pass the checks: {1}"),
    (r"^図の口の塊 \((.*)\) と契約の塊 \((.*)\) が違う$", "the org figure puts the operation in block {1}, the contract says block {2}"),
    (r"^持ち主でない表に書く: (\S+) \(持ち主 (.*)・塊 (.*)\)$", "writes table {1} of owner block {2} from block {3}"),
    (r"^持ち主でない表を読む: (\S+) \(持ち主 (.*)・塊 (.*)\)$", "reads table {1} of owner block {2} from block {3}"),
    (r"^鎖が上限 \((.*)\) を超える: (.*)$", "the job chain is longer than the limit {1}: {2}"),
    (r"^共有の口 (\S+) の式の表に、共通の式でない物 (.*) \(または指紋が合わない\)$", "the expression table of shared mouth {1} has {2}, which are not common expressions (or the fingerprint differs)"),
]
_MISC = [(re.compile(a), b) for a, b in _MISC]


# fix hints for the whole-figure rules that have none of their own (added to an `NG <id> <rule> <text>` line)
FIXR = {
    "R1_op_listed": "add the operation to the org figure as an `op` element with its block, or remove the contract",
    "R1_op_has_contract": "give the org figure's operation a contract, or remove it from the org figure",
    "R2_table_used": "remove the table from the relation figure, or add a contract that uses it",
    "R2_link_used": "remove the link from the relation figure, or add a contract that uses it",
    "R3_party_used": "remove the party from the correlation figure, or add a contract that calls it",
    "R4_task_used": "remove the job from the dependency figure, or add a contract that enqueues it (pass every contract of the project to `figures check`)",
    "R4_no_cycle_off": "set no_cycle to true in the limits of the dependency figure",
}


_SAY_SHAPE_RE = re.compile(r"^(ERROR )?(figure shape is wrong \(\d+\): )(E\d+) (.*)$")
_SAY_MISS_RE = re.compile(r"^(ERROR )?(figure missing|figure unreadable): (.*)$")
_SAY_NG_RE = re.compile(r"^(NG|ERROR) (\S+ \S+ )?(.*)$")


def say(text):
    """検査の外の文 (図の形・全体の図・判・組む) を英語に。「NG <id> <条件> <説明>」の形は、説明だけを訳す。"""
    s = str(text)
    m = _SAY_SHAPE_RE.match(s)
    if m:
        return (m.group(1) or "") + m.group(2) + m.group(3) + " " + say(m.group(4)) + t("  [fix: edit the element named after the colon so that it follows the figure form]", "")
    m = _SAY_MISS_RE.match(s)
    if m:
        return s + t("  [fix: put org.json, relation.json, correlation.json and dependency.json in that directory; `bled new` writes a set]", "")
    m = _SAY_NG_RE.match(s)
    if m and (m.group(1) == "NG" and m.group(2)):
        cond = m.group(2).split()[-1]
        fx = FIXR.get(cond)
        return t("NG %s%s%s" % (m.group(2), say(m.group(3)), ("  [fix: %s]" % fx) if fx else ""), s)
    tr = translate(s)
    if tr is not None:
        return t(tr, s)
    for rx, en in _MISC:
        mm = rx.match(s)
        if mm:
            out = en
            for i, g in enumerate(mm.groups(), 1):
                out = out.replace("{%d}" % i, _phr(g))
            return t(out, s)
    for rx, en in _HEAD_RX:
        mm = rx.match(s)
        if mm:
            g = mm.groups()
            if en == "not found there":
                return t("%s: %s" % ("not in %s" % g[0].split()[0], g[2][2:]), s)
            return t("%s%s: %s" % (en, g[1] or "", g[2]), s)
    return t(_phr(s), s)


def with_fix(code, text):
    f = FIX.get(code)
    return t("%s  [fix: %s]" % (text, f), text) if f else text

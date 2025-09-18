

import re
from typing import List, Tuple, Dict, Any

# Reorganize format
def _cast(v: str):
    v = v.strip()
    if (len(v) >= 2) and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
        return v[1:-1]
    low = v.lower()
    if low in ("null", "none"): return None
    if low in ("true", "false"): return low == "true"
    try: return int(v)
    except: pass
    try: return float(v)
    except: pass
    return v

def _split_simple_csv(line: str) -> List[str]:
    return [p.strip() for p in line.split(",")]

# txt -> dictionary 
def parse_relation_text(text: str) -> Dict[str, Any]:

    # remove empty space and #
    lines = []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith("--"):
            continue
        lines.append(s)
    if not lines:
        raise ValueError("Nothing in the txt")

    header_line = lines[0]
    m = re.match(r'^([A-Za-z_]\w*)\s*\((.*?)\)', header_line)
    if not m:
        raise ValueError("Wrong format in header ex) Employees(EID, Name, Age)")
    name = m.group(1)
    columns = [c.strip() for c in m.group(2).split(",")]

    body_lines: List[str] = []
    all_text = "\n".join(lines)
    blk = re.search(r'\{\s*(.*?)\s*\}', all_text, flags=re.S)
    if blk:
        inner = blk.group(1)
        for raw in inner.splitlines():
            s = raw.strip().rstrip(",")
            if s:
                body_lines.append(s)
    else:
        for s in lines[1:]:
            s = s.strip().rstrip(",")
            if s:
                if s.startswith("(") and s.endswith(")"):
                    s = s[1:-1].strip()
                body_lines.append(s)

    # Making rows
    rows: List[Dict[str, Any]] = []
    for ln in body_lines:
        parts = [_cast(p) for p in _split_simple_csv(ln)]
        row = {columns[i]: (parts[i] if i < len(parts) else None) for i in range(len(columns))}
        rows.append(row)

    return {"name": name, "columns": columns, "rows": rows}

def load_table(path: str, encoding: str = "utf-8") -> Dict[str, Any]:
    with open(path, "r", encoding=encoding) as f:
        text = f.read()
    return parse_relation_text(text)

def Selection(col: str, op: str, value, table: dict):
    result = []

    # Figuare out format ex) int, string
    if isinstance(value, str):
        v = value.strip().strip('"').strip("'")
        if v.isdigit():
            try: value = int(v)
            except: pass
        else:
            try: value = float(v)
            except: value

    # Finding operator
    for row in table["rows"]:
        if col not in row:
            continue
        cell = row[col]
        try:
            ok = False
            if   op == ">"  and cell >  value: ok = True
            elif op == "<"  and cell <  value: ok = True
            elif op in ("=", "==") and cell == value: ok = True
            elif op == "!=" and cell != value: ok = True
            elif op == ">=" and cell >= value: ok = True
            elif op == "<=" and cell <= value: ok = True
            if ok:
                result.append(row)
        except:
            # Notype => skip
            continue

    return result

def Projection(col: str, table: dict):
    #return specific col
    out = []
    for row in table["rows"]:
        if col in row:
            out.append(row[col])
    return out

def UnionCol(col: str, table1: dict, table2: dict, as_table: bool = True):
    # union specific col from two different table, remove duplicated values
    out_vals = []
    seen = set()

    def norm(x):
        return x
    
    #filtering the specific col form table1
    for r in table1["rows"]:
        if col in r:
            v = r[col]; k = norm(v)
            if k not in seen:
                seen.add(k)
                out_vals.append(v)

    #filtering the specific col form table2
    for r in table2["rows"]:
        if col in r:
            v = r[col]; k = norm(v)
            if k not in seen:
                seen.add(k)
                out_vals.append(v)
    
    #if it is not a table
    if not as_table:
        return out_vals

    return {"columns": [col], "rows": [{col: v} for v in out_vals]}

def IntersectionCol(col: str, table1: dict, table2: dict, as_table: bool = True):
    #duplicated element in specific col from table1,2
    s2 = {r[col] for r in table2["rows"] if col in r}
    out_vals, seen = [], set()
    for r in table1["rows"]:
        if col in r and r[col] in s2 and r[col] not in seen:
            seen.add(r[col])
            out_vals.append(r[col])

    if not as_table:
        return out_vals
    return {"columns": [col], "rows": [{col: v} for v in out_vals]}

def DifferenceCol(col: str, table1: dict, table2: dict, as_table: bool = True):
    #table1 - table2 (remove duplicated in table1)
    s2 = {r[col] for r in table2["rows"] if col in r}
    out_vals, seen = [], set()
    for r in table1["rows"]:
        if col in r and r[col] not in s2 and r[col] not in seen:
            seen.add(r[col])
            out_vals.append(r[col])

    if not as_table:
        return out_vals
    return {"columns": [col], "rows": [{col: v} for v in out_vals]}

def Join(table1: dict, table2: dict, on: str) -> dict:
    # merge duplicated col rows
    if on not in table1["columns"] or on not in table2["columns"]:
        raise ValueError(f"'{on}' Can't find the columns in the both tables")

    left_cols = table1["columns"]
    right_cols = table2["columns"]

    out_cols = left_cols[:] 
    alias_right = {}
    for c in right_cols:
        if c == on:
            continue
        if c in left_cols:
            alias = c + "_2"
        else:
            alias = c
        alias_right[c] = alias
        out_cols.append(alias)


    out_rows = []
    for r1 in table1["rows"]:
        for r2 in table2["rows"]:
            if r1[on] == r2[on]:
                new_row = {}
                for c in left_cols:
                    new_row[c] = r1[c]
                for c in right_cols:
                    if c == on:
                        continue
                    new_row[alias_right[c]] = r2[c]
                out_rows.append(new_row)

    return {"columns": out_cols, "rows": out_rows}

# print
def print_table(title, t):
    print("\n==", title, "==")
    print("columns:", t["columns"])
    for r in t["rows"]:
        print(r)

def print_list(title, xs):
    print("\n==", title, "==")
    print(xs)

# Test
if __name__ == "__main__":
    text_A = """
    Employees(EID, Name, Age)
    E1, John, 32
    E2, Alice, 28
    E3, Bob, 29
    """
    text_B = """
    Departments (DID, DName) = {
      D1, Sales
      D2, HR
      D3, Eng
    }
    """
    emp = parse_relation_text(text_A)
    dep = parse_relation_text(text_B)

    print_table("Parsed Employees (A)", emp)
    print_table("Parsed Departments (B)", dep)

    # Selection
    sel1 = Selection("Age", ">", 30, emp)    
    sel2 = Selection("Age", ">", "30", emp)  
    print_list("Selection Age > 30 (int)", sel1)
    print_list("Selection Age > '30' (str)", sel2)

    # Projection
    names = Projection("Name", emp)
    print_list("Projection Name", names)

    # table
    FRENCH = {
        "columns": ["Student_Name", "Roll_Number"],
        "rows": [
            {"Student_Name":"Ram",   "Roll_Number":"01"},
            {"Student_Name":"Mohan", "Roll_Number":"02"},
            {"Student_Name":"Vivek", "Roll_Number":"13"},
            {"Student_Name":"Geeta", "Roll_Number":"17"},
        ]
    }
    GERMAN = {
        "columns": ["Student_Name", "Roll_Number"],
        "rows": [
            {"Student_Name":"Vivek", "Roll_Number":"13"},
            {"Student_Name":"Geeta", "Roll_Number":"17"},
            {"Student_Name":"Shyam", "Roll_Number":"21"},
            {"Student_Name":"Rohan", "Roll_Number":"25"},
        ]
    }

    # relational algebra
    u_names = UnionCol("Student_Name", FRENCH, GERMAN, as_table=True)
    print_table("UnionCol Student_Name (FRENCH ∪ GERMAN)", u_names)

    i_names = IntersectionCol("Student_Name", FRENCH, GERMAN, as_table=True)
    print_table("IntersectionCol Student_Name (FRENCH ∩ GERMAN)", i_names)

    d_names = DifferenceCol("Student_Name", FRENCH, GERMAN, as_table=True)
    print_table("DifferenceCol Student_Name (FRENCH − GERMAN)", d_names)

    # Join
    j = Join(FRENCH, GERMAN, "Roll_Number")
    print_table("Join on Roll_Number (FRENCH ⋈ GERMAN)", j)


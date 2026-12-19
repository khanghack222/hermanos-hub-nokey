"""luautil.py — sinh literal Lua an toàn từ chuỗi Python."""

BS = chr(92)
DQ = chr(34)


def lua_str(s, chunk=2000):
    toks = []
    for ch in s:
        o = ord(ch)
        if ch == BS:
            toks.append(BS + BS)
        elif ch == DQ:
            toks.append(BS + DQ)
        elif ch == "\n":
            toks.append(BS + "n")
        elif ch == "\r":
            toks.append(BS + "r")
        elif ch == "\t":
            toks.append(BS + "t")
        elif 32 <= o < 127:
            toks.append(ch)
        else:
            toks.append(BS + "%03d" % o)
    parts = ["".join(toks[i:i + chunk]) for i in range(0, len(toks), chunk)] or [""]
    return "table.concat({" + ",".join(DQ + p + DQ for p in parts) + '}, "")'

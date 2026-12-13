import io
p = r"E:\UE_ArtEffect_Burn\Tools\lightning\fx_toggle.py"
s = io.open(p, encoding="utf-8").read()
s = s.replace("main()\n", """try:
    main()
except Exception:
    import traceback
    lines.append("TRACEBACK:")
    lines.append(traceback.format_exc())
    flush()
    raise
""")
io.open(p, "w", encoding="utf-8").write(s)
print("wrapped")

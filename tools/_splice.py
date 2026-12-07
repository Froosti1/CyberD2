import io

START = "# ------------------------------------------------------- 2. operator trajectories"
END = "# ------------------------------------------------------------ 3. operator answers"

src = open("/home/user/build_sft7.py", encoding="utf-8").read()
new = open("/home/user/_traj_section.py", encoding="utf-8").read()

i = src.index(START)
j = src.index(END)
out = src[:i] + new + src[j:]
open("/home/user/build_sft7.py", "w", encoding="utf-8").write(out)
print("spliced: kept %d + new %d + tail %d = %d chars"
      % (i, len(new), len(src) - j, len(out)))

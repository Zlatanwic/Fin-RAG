# excel_to_json.py   —— 一键转换 test_100.xlsx → test_100.json
import pandas as pd
import json

# ================= 基本不用改，直接跑就行 =================
excel_file = "test_100.xlsx"      # 你的文件名

# 读取Excel（自动识别有表头）
df = pd.read_excel(excel_file)

# 打印前5行看看列名对不对（第一次跑可以打开注释看看）
# print(df.head())

# 假设你的列名就是 "question_id" 和 "question"（你贴出来的就是）
data = []
for _, row in df.iterrows():
    q_id = str(row["question_id"]).strip()
    question = str(row["question"]).strip()
    data.append({
        "question_id": q_id,
        "question": question
    })

# 保存成标准 test_100.json
with open("test_100.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"转换完成！共 {len(data)} 条问题 → test_100.json")
print("现在直接运行下面这句就出结果了：")
print("python run_100.py")
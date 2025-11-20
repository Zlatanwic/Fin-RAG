import json

# 配置：你的原始结果文件
INPUT_FILE = "result.json"
OUTPUT_FILE = "result_fixed.json"

def main():
    print("🛠️ 开始执行 ID 格式强制修复...")
    
    try:
        with open(INPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"❌ 读取失败: {e}")
        return

    fixed_data = []
    for item in data:
        old_id = str(item["question_id"])
        
        # --- 核心修复逻辑 ---
        # 提取数字部分
        # 如果 old_id 是 "130.0" 或 "130"，都转成整数 130
        try:
            num_part = int(float(old_id))
        except:
            # 如果转不了数字，就保持原样（防止报错）
            print(f"⚠️ 警告: ID {old_id} 无法转为数字，保持原样")
            num_part = old_id

        # 拼接成官方 Q20231001xxx 格式
        # 注意：这里假设所有题目的前缀都是 Q20231001
        # 如果是整数，补齐为3位，例如 1 -> 001, 21 -> 021, 130 -> 130
        if isinstance(num_part, int):
            new_id = f"Q20231001{num_part:03d}"
        else:
            new_id = old_id

        # 构造新对象
        new_item = {
            "question_id": new_id,
            "knowledge_points": item["knowledge_points"]
        }
        fixed_data.append(new_item)

    # 保存
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(fixed_data, f, ensure_ascii=False, indent=2)

    print(f"✅ 修复完成！已生成 {OUTPUT_FILE}")
    print(f"   ID 变更示例: {data[0]['question_id']} -> {fixed_data[0]['question_id']}")
    print("👉 请将 result_fixed.json 重命名为 result.json 并提交！")

if __name__ == "__main__":
    main()
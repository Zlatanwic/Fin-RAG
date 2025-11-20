import json
import pandas as pd

# 请根据你的实际文件名修改这里
RESULT_FILE = "result.json"
TEST_FILE = "test_100.csv" 

def main():
    print(f"正在检查结果文件: {RESULT_FILE} ...")
    
    try:
        # 1. 检查 JSON 格式
        with open(RESULT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            print("❌ 致命错误: result.json 顶层必须是一个列表 [ ... ]")
            return
            
        print(f"✅ JSON 格式正确，包含 {len(data)} 个答案")

        if len(data) == 0:
            print("❌ 致命错误: 结果列表为空！")
            return

        # 2. 检查字段要求
        first_item = data[0]
        if "question_id" not in first_item or "knowledge_points" not in first_item:
            print(f"❌ 致命错误: 缺少字段。当前字段: {list(first_item.keys())}")
            return
            
        if not isinstance(first_item["knowledge_points"], list):
            print("❌ 致命错误: knowledge_points 必须是列表")
            return

        # 检查 Top3 限制
        kp_len = len(first_item["knowledge_points"])
        if kp_len != 3:
            print(f"⚠️ 警告: 知识点数量为 {kp_len}，官方建议每个问题返回 Top3")
        else:
            print("✅ 知识点数量检查通过 (Top3)")

        # 3. 检查 ID 是否匹配 (这是 0 分的最常见原因)
        print(f"正在读取测试集: {TEST_FILE} ...")
        try:
            df = pd.read_csv(TEST_FILE, encoding='utf-8')
        except:
            try:
                df = pd.read_csv(TEST_FILE, encoding='gbk')
            except:
                df = pd.read_excel(TEST_FILE)

        # 尝试自动寻找 ID 列
        cols = df.columns.tolist()
        # 优先找 'id', 'question_id', '序号' 等关键词
        id_col = next((c for c in cols if 'id' in str(c).lower() or '序号' in str(c)), cols[0])
        print(f"自动识别测试集 ID 列为: [{id_col}]")
        
        # 强制转换为字符串并去除空格，确保精确匹配
        csv_ids = set(str(x).strip() for x in df[id_col].values)
        json_ids = set(str(x["question_id"]).strip() for x in data)
        
        # 检查是否有遗漏
        missing = csv_ids - json_ids
        if missing:
            print(f"❌ 致命错误: 有 {len(missing)} 个问题没有回答！")
            print(f"   示例遗漏 ID: {list(missing)[:5]}")
            print("   请检查 run_retrieval.py 中是否正确读取了 ID 列。")
        else:
            print("✅ 完美！所有测试集 ID 均已覆盖。")

        # 检查是否有 ID 格式不匹配 (例如 csv里是 '1'，json里是 '1.0')
        # 取交集看一眼
        common = csv_ids.intersection(json_ids)
        if len(common) == 0:
            print("❌ 致命错误: ID 完全不匹配！可能是类型问题 (如整数 vs 浮点数字符串)。")
            print(f"   CSV ID 示例: {list(csv_ids)[:3]}")
            print(f"   JSON ID 示例: {list(json_ids)[:3]}")

    except Exception as e:
        print(f"❌ 检查过程中发生错误: {e}")

if __name__ == "__main__":
    main()
import re
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableLambda

## 为了更好的安全性，从 .env 文件加载环境变量
## from dotenv import load_dotenv
## load_dotenv()
## 确保你的 OPENAI_API_KEY 在 .env 文件中设置

## 初始化语言模型（推荐使用 ChatOpenAI）
llm = ChatOpenAI(
    api_key="sk-757827ec41db4daa9bd6ea9cce683e07",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",  # 千问的兼容端点
    model="qwen-turbo",
    temperature=0
)

## --- 提示词 1：提取信息 ---
prompt_extract = ChatPromptTemplate.from_template(
    "从以下文本中提取技术规格：\n\n{text_input}"
)

## --- 提示词 2：转换为 JSON ---
prompt_transform = ChatPromptTemplate.from_template(
    "将以下规格转换为 JSON 对象，使用 'cpu'、'memory' 和 'storage' 作为键：\n\n{specifications}"
)

## --- 利用 LCEL 构建处理链 ---
## StrOutputParser() 将 LLM 的消息输出转换为简单字符串。
extraction_chain = prompt_extract | llm | StrOutputParser()

## --- 创建自定义打印函数 ---
def print_extraction_result(input_dict):
    """打印 extraction_chain 的输出"""
    print("\n" + "="*60)
    print("DEBUG: extraction_chain 的输出")
    print("="*60)
    print(f"类型: {type(input_dict)}")
    
    if isinstance(input_dict, dict):
        for key, value in input_dict.items():
            print(f"键 '{key}':")
            print(f"  类型: {type(value)}")
            print(f"  值: {repr(value)}")
            print(f"  长度: {len(value) if hasattr(value, '__len__') else 'N/A'}")
    else:
        print(f"值: {repr(input_dict)}")
        print(f"类型: {type(input_dict)}")
    
    print("="*60)
    return input_dict

## --- 方法1: 使用 RunnableLambda 打印中间结果 ---
print_middleware = RunnableLambda(print_extraction_result)

def format_specifications(spec_input):
    """将提取的规格格式化，确保能对应到指定key"""
    
    # 处理两种可能的输入：字典或字符串
    if isinstance(spec_input, dict):
        print(f"\n原始提取结果(字典): {spec_input}")
        spec_str = spec_input.get("specifications", "")
        print(f"提取的字符串: {spec_str}")
    else:
        spec_str = spec_input
        print(f"\n原始提取结果(字符串): {spec_str}")
    
    # 如果 spec_str 为空，直接返回空字符串
    if not spec_str:
        formatted = "cpu: 未提及\nmemory: 未提及\nstorage: 未提及"
        print(f"格式化后: {formatted}")
        return formatted
    
    # 初始化结果字典
    result = {
        "cpu": None,
        "memory": None,
        "storage": None
    }
    
    # 尝试用规则提取
    # 1. 提取CPU信息
    cpu_patterns = [
        r'(\d+\.?\d*\s*GHz[^,，]*(?:处理器|CPU|芯片))',
        r'(处理器[：:]\s*[^,，]+)',
        r'(CPU[：:]\s*[^,，]+)',
        r'([^,，]*(?:核|核心)[^,，]*处理器)'
    ]
    
    for pattern in cpu_patterns:
        match = re.search(pattern, spec_str, re.IGNORECASE)
        if match:
            result["cpu"] = match.group(1).strip()
            break
    
    # 2. 提取内存信息
    memory_patterns = [
        r'(\d+\s*GB[^,，]*(?:内存|RAM))',
        r'(内存[：:]\s*[^,，]+)',
        r'(RAM[：:]\s*[^,，]+)',
        r'(\d+\s*GB(?:\s*DDR\d)?)'
    ]
    
    for pattern in memory_patterns:
        match = re.search(pattern, spec_str, re.IGNORECASE)
        if match:
            result["memory"] = match.group(1).strip()
            break
    
    # 3. 提取存储信息
    storage_patterns = [
        r'(\d+\s*[TGM]B[^,，]*(?:固态硬盘|SSD|硬盘|存储))',
        r'(存储[：:]\s*[^,，]+)',
        r'(硬盘[：:]\s*[^,，]+)',
        r'(SSD[：:]\s*[^,，]+)',
        r'(\d+\s*[TGM]B(?:\s*NVMe)?(?:\s*SSD)?)'
    ]
    
    for pattern in storage_patterns:
        match = re.search(pattern, spec_str, re.IGNORECASE)
        if match:
            result["storage"] = match.group(1).strip()
            break
    
    # 如果规则提取失败，尝试基于关键词提取
    if any(v is None for v in result.values()):
        print("规则提取不完整，尝试关键词提取...")
        
        # 简单的关键词匹配
        lines = spec_str.split('\n')
        for line in lines:
            line_lower = line.lower()
            # 移除Markdown标记
            line_clean = re.sub(r'\*\*|\*', '', line)
            
            if '处理器' in line_lower and result["cpu"] is None:
                # 提取处理器信息
                cpu_match = re.search(r'处理器[：:]\s*(.+)', line_clean)
                if cpu_match:
                    result["cpu"] = cpu_match.group(1).strip()
                elif '：' in line_clean:
                    result["cpu"] = line_clean.split('：', 1)[1].strip()
                elif ': ' in line_clean:
                    result["cpu"] = line_clean.split(': ', 1)[1].strip()
            
            elif '内存' in line_lower and result["memory"] is None:
                # 提取内存信息
                mem_match = re.search(r'内存[：:]\s*(.+)', line_clean)
                if mem_match:
                    result["memory"] = mem_match.group(1).strip()
                elif '：' in line_clean:
                    result["memory"] = line_clean.split('：', 1)[1].strip()
                elif ': ' in line_clean:
                    result["memory"] = line_clean.split(': ', 1)[1].strip()
            
            elif '存储' in line_lower and result["storage"] is None:
                # 提取存储信息
                storage_match = re.search(r'存储[：:]\s*(.+)', line_clean)
                if storage_match:
                    result["storage"] = storage_match.group(1).strip()
                elif '：' in line_clean:
                    result["storage"] = line_clean.split('：', 1)[1].strip()
                elif ': ' in line_clean:
                    result["storage"] = line_clean.split(': ', 1)[1].strip()
    
    # 格式化输出字符串
    formatted = "\n".join([f"{k}: {v if v else '未提及'}" for k, v in result.items()])
    print(f"格式化后:\n {formatted}")
    
    return formatted

# 创建中间处理链
format_middleware = RunnableLambda(format_specifications)

## 完整的链将提取链的输出传递到转换提示词的 'specifications' 变量中。
full_chain = (
    {"specifications": extraction_chain}
    | print_middleware
    | format_middleware
    | prompt_transform
    | llm
    | StrOutputParser()
)

## --- 运行链 ---
input_text = "新款笔记本电脑型号配备 3.5 GHz 八核处理器、16GB 内存和 1TB NVMe 固态硬盘。"

## 使用输入文本字典执行链。
final_result = full_chain.invoke({"text_input": input_text})

print("\n--- 最终 JSON 输出 ---")
print(final_result)
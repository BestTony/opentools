import xmindparser #  需要先下载对应的xmindparser库
import csv,configparser,datetime
from pathlib import Path
"""
Author: v_catozhang(张涛)
"""

config = configparser.ConfigParser(default_section="GLOBAL")
config.read("xmindcase_to_csv_setting.ini")
# 读取 xmind_case_to_csv_setting.in 文件中的配置项
CASENAME = config.get("GLOBAL", "casename")
PRE_CONDITION = config.get("GLOBAL", "pre_condition")
CASE_PRIORITY = config.get("GLOBAL", "case_priority")
STEPS = config.get("GLOBAL", "steps")
EXPECTED = config.get("GLOBAL", "expectd")
DIRECTORY_PATH = config.get("GLOBAL", "directoryPath")
PRIORITY_RULE = config.get("CASE_RULE", "priority_rule")
XMIND_PATH = config.get("FILE_PATH",  "xmind_path")
PATH_SEP = config.get("CASE_RULE", "path_sep")

# 定义空值默认文案（可自定义）
EMPTY_STEP_DEFAULT = "无测试步骤"
EMPTY_EXPECT_DEFAULT = "无预期结果"

class XmindCaseToCsvTool():

    def __init__(self, path):
        self.raw_case_dict = xmindparser.xmind_to_dict(path)

    def first_parse_xmind_case_data(self, topic, current_dr="", testcase_list=None):
        """
            递归解析xmind数据，提取原始用例信息（保留前置条件换行符）
            :param topic: 当前待解析的topic字典
            :param current_dr: 当前拼接的目录路径
            :param testcase_list: 存储原始用例信息的列表
            :return: 原始用例信息列表
            """
        if testcase_list is None:
            testcase_list = []

        title: str = topic.get("title", "无标题")
        # 1. 处理目录节点（*开头）
        if title.startswith("*"):
            # 去除首部的*，并去除两端空格
            dir_name = title.lstrip("*").strip()
            new_dir = f"{current_dr}{PATH_SEP}{dir_name}" if current_dr else dir_name
            if "topics" in topic and topic["topics"]:
                for child_topic in topic["topics"]:
                    self.first_parse_xmind_case_data(child_topic, new_dir, testcase_list)
            return testcase_list

        # 2. 处理用例节点（#结尾）
        elif title.endswith("#"):
            case_name = title.rstrip("#").strip()
            priority = ",".join(topic.get("labels", ["无优先级"]))
            priority_value = PRIORITY_RULE.split(",")
            # 如果优先级不符合规范则将其设为undefine
            if priority not in priority_value:
                priority = "undefine"

            # 如果前置条件有原始换行符需要保留
            pre_condition = topic.get("note", "无前置条件")
            step_list = []  # 存储当前用例的所有步骤
            expect_list = []  # 存储当前用例的所有预期结果

            # 收集步骤和预期结果
            def collect_step_expect(sub_topic):
                sub_title = sub_topic.get("title", "无步骤").strip()
                if not sub_title.endswith("#") and "topics" in sub_topic and sub_topic["topics"]:
                    # 提取步骤
                    step_list.append(sub_title)
                    # 提取预期结果
                    sub_expect = []
                    for expect_topic in sub_topic["topics"]:
                        expect_desc = expect_topic.get("title", "无预期结果").strip()
                        if "topics" in expect_topic and expect_topic["topics"]:
                            deep_expect = collect_step_expect(expect_topic)
                            sub_expect.extend(deep_expect)
                        else:
                            sub_expect.append(expect_desc)
                    expect_list.append(";".join(sub_expect))
                else:
                    return [sub_title.strip()]
                return []

            if "topics" in topic and topic["topics"]:
                for child_topic in topic["topics"]:
                    collect_step_expect(child_topic)

            # 储存原始用例信息（一条用例对应一组步骤和预期结果）
            testcase_list.append(
                {
                    DIRECTORY_PATH: current_dr,
                    CASENAME: case_name,
                    CASE_PRIORITY: priority,
                    PRE_CONDITION: pre_condition,
                    STEPS: step_list,
                    EXPECTED: expect_list
                }
            )

        # 3. 非目录/非用例节点，递归向下
        else:
            if "topics" in topic and topic["topics"]:
                for child_topics in topic["topics"]:
                    self.first_parse_xmind_case_data(child_topics, current_dr, testcase_list)
            return testcase_list

    def second_pretty_output_case(self, original_data):
        """
        美化用例的输出格式
        :param original_data: 原始解析数据
        :return: 合并后的测试用例列表
        """
        merged_dic = {}
        for item in original_data:
            # 用例名作为key
            case_name = item[CASENAME]
            merged_dic[case_name] = {
                DIRECTORY_PATH: item[DIRECTORY_PATH],
                CASENAME: case_name,
                CASE_PRIORITY: item[CASE_PRIORITY],
                PRE_CONDITION: item[PRE_CONDITION],
                # 空列表兜底：若步骤列表为空，填充默认值列表
                STEPS: item[STEPS].copy() if item[STEPS] else [EMPTY_STEP_DEFAULT],
                # 空列表兜底：若预期结果列表为空，填充默认值列表
                EXPECTED: item[EXPECTED].copy() if item[EXPECTED] else [EMPTY_EXPECT_DEFAULT]
            }

        # 转换为最终列表，并格式化步骤和预期结果
        merged_result = []
        for case_info in merged_dic.values():
            # 格式化步骤（自动编号，换行分隔）
            formatted_steps = []
            for idx, step in enumerate(case_info[STEPS], 1):
                formatted_steps.append(f"{idx}. {step}")
            case_info[STEPS] = "\n".join(formatted_steps)

            # 格式化预期结果（自动编号，换行分隔）
            formatted_expects = []
            for idx, expect in enumerate(case_info[EXPECTED], 1):
                formatted_expects.append(f"{idx}. {expect}")
            case_info[EXPECTED] = "\n".join(formatted_expects)
            merged_result.append(case_info)

        return merged_result

    # 写入 CSV文件
    def third_write_pretty_testcase_to_csv(self, merged_data, csv_path="测试用例.csv"):
        csv_header = [DIRECTORY_PATH, CASENAME, CASE_PRIORITY, PRE_CONDITION, STEPS, EXPECTED]

        try:
            with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=csv_header)
                writer.writeheader()
                # 依次写入用例
                for case in merged_data:
                    writer.writerow(case)

            print(f"✅ 测试用例已写入：{csv_path}")
            print(f"✅ 共生成 {len(merged_data)} 条用例数据")
            # 打印预览
            for case in merged_data:
                print(f"📂 目录路径：{case[DIRECTORY_PATH]}")
                print(f"📝 用例名：{case[CASENAME]}")
                print(f"🔰 优先级：{case[CASE_PRIORITY]}")
                print(f"📌 前置条件：\n     {case[PRE_CONDITION]}")
                print(f"🔢 步骤：\n{case[STEPS]}")
                print(f"🎯 预期结果：\n{case[EXPECTED]}")
                print("-" * 59)

        except Exception as e:
            print(f"❌ 写入CSV失败：{str(e)}")

if __name__ == '__main__':
    # CSV格式用例保存的目录（当前路径下的CsvCaseFloder文件夹内）
    target_dir = Path.cwd() / 'CsvCaseFloder'
    target_dir_absolute = target_dir.absolute()
    try:
        if not target_dir.exists():
            target_dir.mkdir(parents=True, exist_ok=True)
            print(f"📁 目录创建成功：{target_dir_absolute}")
        else:
            print(f"📁 目录已存在：{target_dir_absolute}")
    except PermissionError:
        print(f"❌ 权限不足，无法创建目录：{target_dir_absolute}")
    except Exception as e:
        print(f"❌ 创建目录失败：{str(e)}")
    # 文件名按照日期时间进行动态获取
    str_time_prefix = datetime.datetime.now().strftime("%Y%m%d_%H_%M_%S.%f")
    # 拼接保存输出csv格式的用例路径
    path = target_dir / str(str_time_prefix + '.csv')
    xmind_tool = XmindCaseToCsvTool(XMIND_PATH)
    # 获取第一张画布中的主题
    raw_dict_data = xmind_tool.raw_case_dict[0]["topic"]
    # print(raw_dict_data)
    # 解析原始字典数据
    original_data = xmind_tool.first_parse_xmind_case_data(raw_dict_data)
    # 对原始字典中的内容进行美化组合
    pretty_data = xmind_tool.second_pretty_output_case(original_data)
    # 将用例写入到csv文件
    xmind_tool.third_write_pretty_testcase_to_csv(pretty_data, path)

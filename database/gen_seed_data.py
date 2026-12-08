# -*- coding: utf-8 -*-
"""按 05/06 设计文档生成两库的完整链路业务数据。

链路：销售订单 -> MRP -> 请购 -> 采购订单 -> 采购入库 -> 领料出库 -> 生产工单
      -> 委外 -> 完工入库 -> 销售出库 -> 应收/应付 -> 凭证/科目余额 -> 回款核销
30 笔订单贯穿全链路；主数据、系统库各表 30 条量级；所有 scope_* 锚点回填。
输出 03_seed_erp.sql / 04_seed_system.sql，可重复生成。
"""
import io
import os
import json
import hashlib
import datetime
from collections import OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))
START = datetime.date(2026, 1, 6)
ERP_DB = 'ai_erp_test'
SYS_DB = 'ai_erp_system'


def d(n):
    return START + datetime.timedelta(days=n)


def s(n):
    return d(n).strftime('%Y-%m-%d')


def dt(n, h=9, m=0):
    return '%s %02d:%02d:00' % (s(n), h, m)


def no(prefix, i):
    return '%s2026-%04d' % (prefix, i)


def m(x):
    return round(float(x) + 1e-9, 2)


def load_cols(tsv):
    out = OrderedDict()
    for line in io.open(os.path.join(BASE, tsv), encoding='utf-8'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 6:
            continue
        t, c, ty, nul, df, cm = p
        out.setdefault(t, OrderedDict())[c] = (ty, nul, df)
    return out


def q(v):
    if v is None:
        return 'NULL'
    if isinstance(v, bool):
        return '1' if v else '0'
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (dict, list)):
        v = json.dumps(v, ensure_ascii=False, separators=(',', ':'))
    elif isinstance(v, (datetime.date, datetime.datetime)):
        v = v.strftime('%Y-%m-%d %H:%M:%S') if isinstance(v, datetime.datetime) else v.strftime('%Y-%m-%d')
    v = str(v).replace('\\', '\\\\').replace("'", "''")
    return "'" + v + "'"


class Writer(object):
    AUTO = ('is_deleted', 'creator', 'auditor', 'created_at', 'updated_at',
            'create_time', 'audit_time', 'scope_dept_code', 'scope_wh_code', 'scope_emp_code')

    def __init__(self, db, colmap):
        self.db = db
        self.cols = colmap
        self.buf = []
        self.count = {}

    def add(self, table, row, ctx=None):
        ctx = ctx or {}
        cols = self.cols[table]
        auto = {
            'is_deleted': 0,
            'creator': ctx.get('creator'),
            'auditor': ctx.get('auditor'),
            'created_at': ctx.get('ts'),
            'updated_at': ctx.get('ts'),
            'create_time': ctx.get('ts'),
            'audit_time': ctx.get('audit_ts'),
            'scope_dept_code': ctx.get('dept'),
            'scope_wh_code': ctx.get('wh'),
            'scope_emp_code': ctx.get('emp'),
        }
        for k in self.AUTO:
            if k in cols and k not in row:
                row[k] = auto[k]
        # 部分关联表未设备注列，装饰性备注直接忽略
        if 'remark' in row and 'remark' not in cols:
            del row['remark']
        unknown = set(row) - set(cols)
        if unknown:
            raise ValueError('%s 未知字段 %s' % (table, sorted(unknown)))
        missing = [c for c, (ty, nul, df) in cols.items()
                   if nul == 'NO' and df == '~NULL~' and c != 'id' and c not in row]
        if missing:
            raise ValueError('%s 缺必填字段 %s' % (table, missing))
        keys = [k for k in row if k in cols]
        self.buf.append('INSERT INTO `%s` (%s) VALUES (%s);' % (
            table, ','.join('`%s`' % k for k in keys), ','.join(q(row[k]) for k in keys)))
        self.count[table] = self.count.get(table, 0) + 1

    def dump(self, path):
        head = ['-- 完整链路业务数据 / 依据 05、06 设计文档生成',
                'SET NAMES utf8mb4;', 'USE `%s`;' % self.db,
                'SET SESSION FOREIGN_KEY_CHECKS=0;', '']
        for t in self.cols:
            head.append('TRUNCATE TABLE `%s`;' % t)
        head.append('')
        io.open(os.path.join(BASE, path), 'w', encoding='utf-8', newline='\n').write('\n'.join(head) + '\n'.join(self.buf) + '\n')
        print(path, '表数=%d 行数=%d' % (len(self.count), sum(self.count.values())))


def C(day, dept, wh, emp, h=9, audited=True, auditor='E001'):
    return dict(ts=dt(day, h), audit_ts=dt(day, h + 1) if audited else None,
                creator=emp, auditor=auditor if audited else None,
                dept=dept, wh=wh, emp=emp)


# ---------------------------------------------------------------- 主数据
DEPTS = [
    ('总经办', '行政'), ('销售部', '销售'), ('华东销售办事处', '销售'), ('华南销售办事处', '销售'),
    ('华北销售办事处', '销售'), ('计划部', '生产'), ('采购部', '采购'), ('供应商管理部', '采购'),
    ('原材料仓储部', '仓储'), ('成品仓储部', '仓储'), ('机加工车间', '生产'), ('装配一车间', '生产'),
    ('表面处理车间', '生产'), ('电子装联车间', '生产'), ('质量检验部', '生产'), ('设备管理部', '生产'),
    ('工艺技术部', '生产'), ('财务部', '财务'), ('成本会计部', '财务'), ('人力资源部', '行政'),
    ('信息技术部', '行政'), ('售后服务部', '销售'), ('物流运输部', '仓储'), ('安全环保部', '行政'),
    ('研发中心', '行政'), ('委外管理部', '采购'), ('计量室', '生产'), ('包装车间', '生产'),
    ('资金结算部', '财务'), ('审计部', '财务'),
]
NAMES = ['陈立新', '王海燕', '李文博', '赵敏', '刘建国', '周晓峰', '吴桂芳', '徐志强', '孙丽', '马俊',
         '朱红梅', '胡卫东', '郭静', '何振华', '高翔', '林秀英', '罗建华', '郑宇', '梁思远', '谢春霞',
         '宋伟', '唐雪梅', '许光亮', '邓亚萍', '冯涛', '韩璐', '曹阳', '彭丽娟', '曾庆丰', '董洁']
ACCOUNTS = ['chenlx', 'wanghy', 'liwb', 'zhaomin', 'liujg', 'zhouxf', 'wugf', 'xuzq', 'sunli', 'majun',
            'zhuhm', 'huwd', 'guojing', 'hezh', 'gaoxiang', 'linxy', 'luojh', 'zhengyu', 'liangsy', 'xiecx',
            'songwei', 'tangxm', 'xugl', 'dengyp', 'fengtao', 'hanlu', 'caoyang', 'penglj', 'zengqf', 'dongjie']
CUSTOMERS = [
    '苏州恒瑞精密机械有限公司', '无锡华辰自动化设备有限公司', '上海电气传动系统有限公司', '杭州中控智能科技有限公司',
    '南京南瑞工业控制有限公司', '宁波海天塑机集团有限公司', '青岛海尔工业装备有限公司', '济南二机床集团有限公司',
    '武汉华中数控股份有限公司', '长沙三一智能装备有限公司', '广州弘度机电设备有限公司', '深圳汇川技术股份有限公司',
    '东莞劲胜精密组件有限公司', '佛山美的工业技术有限公司', '厦门ABB低压电器设备有限公司', '福州福大自动化科技有限公司',
    '成都东方电气自动控制有限公司', '重庆川仪自动化股份有限公司', '西安陕鼓动力股份有限公司', '太原重工股份有限公司',
    '沈阳新松机器人自动化有限公司', '大连机床集团有限责任公司', '天津中环电气集团有限公司', '北京和利时系统工程有限公司',
    '石家庄科林电气股份有限公司', '郑州郑煤机智能装备有限公司', '合肥合锻智能制造股份有限公司', '常州新誉机电有限公司',
    '温州正泰电器股份有限公司', '烟台艾睿光电科技有限公司',
]
SUPPLIERS = [
    '江苏昌盛铝业有限公司', '上海宝钢钢材贸易有限公司', '江西铜业精密铜箔有限公司', '东莞信越硅胶制品有限公司',
    '深圳景旺电子股份有限公司', '嘉兴斯达半导体有限公司', '南通江海电容器股份有限公司', '广东风华高新科技股份有限公司',
    '浙江得润连接器有限公司', '昆山沪光线束有限公司', '瓦房店轴承集团有限责任公司', '东莞曜越散热科技有限公司',
    '苏州东山精密制造股份有限公司', '无锡华润微电子有限公司', '常州星宇车灯股份有限公司', '宁波均胜电子股份有限公司',
    '青岛海信宽带多媒体有限公司', '天津中环半导体股份有限公司', '安徽铜峰电子股份有限公司', '厦门宏发电声股份有限公司',
    '惠州亿纬锂能股份有限公司', '中山大洋电机股份有限公司', '珠海格力电工有限公司', '湖南长沙长缆电工有限公司',
    '河南许继电气有限公司', '山东浪潮华光光电子有限公司', '四川长虹精密电子科技有限公司', '陕西烽火电子股份有限公司',
    '北京七星华创电子有限公司', '福建宁德新能源科技有限公司',
]
OUTSOURCERS = [
    '昆山精诚金属制品有限公司', '苏州华宇表面处理有限公司', '无锡恒通电镀有限公司', '东莞联盛五金加工有限公司',
    '宁波北仑精密机加工厂', '常州金坛喷涂有限公司', '深圳宝安电子装联有限公司', '中山小榄注塑加工厂',
    '上海青浦线束加工厂', '天津滨海机加工有限公司', '青岛即墨铸造有限公司', '武汉光谷精密制造有限公司',
    '成都郫都机械加工厂', '重庆璧山表面处理有限公司', '西安高新区钣金加工厂', '郑州荥阳五金制品有限公司',
    '合肥包河电子装配有限公司', '佛山顺德五金喷涂有限公司', '厦门同安精密模具有限公司', '温州乐清接线加工厂',
    '烟台开发区机加工有限公司', '沈阳铁西金属结构厂', '大连金州精密铸造有限公司', '长沙麓谷电子装联有限公司',
    '南京江宁钣金加工有限公司', '杭州萧山热处理有限公司', '济南章丘锻造有限公司', '福州马尾喷涂加工厂',
    '南昌经开区五金厂', '石家庄栾城机加工有限公司',
]
MATERIALS = [
    ('铝合金压铸外壳', 'AL-6063 / 220x160x60', '套', '原材料', '外购', 86.00),
    ('冷轧钢板', 'SPCC / 1.5mm', 'kg', '原材料', '外购', 7.80),
    ('电解铜箔', 'T2 / 0.035mm', 'kg', '原材料', '外购', 92.50),
    ('硅胶密封圈', 'VMQ / φ120', '件', '原材料', '外购', 3.60),
    ('四层印制电路板', 'FR-4 / 180x120', '片', '原材料', '外购', 48.00),
    ('IGBT 功率模块', '1200V / 50A', '只', '原材料', '外购', 265.00),
    ('铝电解电容', '450V / 470uF', '只', '原材料', '外购', 12.80),
    ('贴片电阻', '0805 / 10K', '盘', '原材料', '外购', 26.00),
    ('工业连接器', 'M12 / 8芯', '套', '原材料', '外购', 18.50),
    ('屏蔽线束', 'UL2464 / 1.5m', '条', '原材料', '外购', 22.40),
    ('深沟球轴承', '6205-2RS', '套', '原材料', '外购', 16.90),
    ('铝型材散热器', 'AL-6061 / 200x80', '件', '原材料', '外购', 34.00),
    ('控制主板组件', 'PCB-A / 主控板', '套', '半成品', '自制', 420.00),
    ('驱动板组件', 'PCB-B / 功率驱动', '套', '半成品', '自制', 385.00),
    ('机加工壳体', 'CNC / 铝壳成品', '件', '半成品', '自制', 168.00),
    ('装配机芯', 'MC-200 / 机芯总成', '套', '半成品', '自制', 760.00),
    ('电源模块组件', 'PWR-24V / 组件', '套', '半成品', '自制', 310.00),
    ('包装组件', '纸箱+内衬 / 标准', '套', '半成品', '外购', 28.00),
    ('工业控制器 IC-200', 'IC-200 / 标准型', '台', '产成品', '自制', 2480.00),
    ('伺服驱动器 SD-300', 'SD-300 / 750W', '台', '产成品', '自制', 3260.00),
    ('变频器 VF-500', 'VF-500 / 5.5kW', '台', '产成品', '自制', 4150.00),
    ('人机界面 HMI-70', 'HMI-70 / 7寸', '台', '产成品', '自制', 1580.00),
    ('可编程控制器 P-120', 'P-120 / 32点', '台', '产成品', '自制', 2890.00),
    ('温控模块 TC-80', 'TC-80 / 8通道', '台', '产成品', '自制', 1360.00),
    ('工业网关 GW-60', 'GW-60 / 双网口', '台', '产成品', '自制', 2150.00),
    ('开关电源 PM-400', 'PM-400 / 24V', '台', '产成品', '自制', 980.00),
    ('无铅焊锡丝', 'Sn99.3Cu0.7 / 0.8mm', '卷', '辅料', '外购', 148.00),
    ('导热硅脂', 'TG-200 / 1kg', '罐', '辅料', '外购', 96.00),
    ('瓦楞包装纸箱', '五层 / 400x300x250', '个', '辅料', '外购', 8.50),
    ('不干胶标签', '哑银 / 60x40', '卷', '辅料', '外购', 42.00),
]
WAREHOUSES = [
    ('原材料一号库', '原材料仓', 'D09', 'W01'), ('原材料二号库', '原材料仓', 'D09', 'W02'),
    ('成品中心库', '成品仓', 'D10', 'W03'), ('半成品中转库', '半成品仓', 'D10', 'W04'),
    ('装配线边库', '车间仓', 'D12', 'W05'), ('辅料及包材库', '原材料仓', 'D09', 'W06'),
    ('不良品隔离库', '不良品仓', 'D15', 'W07'), ('委外件暂存库', '半成品仓', 'D26', 'W08'),
    ('华东区域成品仓', '成品仓', 'D03', 'W09'), ('供应商寄售仓', '原材料仓', 'D08', 'W10'),
]
WORKSHOPS = [
    ('机加工车间', '加工车间', 'D11'), ('装配一车间', '装配车间', 'D12'), ('装配二车间', '装配车间', 'D12'),
    ('电子装联车间', '装配车间', 'D14'), ('表面处理车间', '加工车间', 'D13'), ('包装车间', '装配车间', 'D28'),
    ('质量检验工位', '质检工位', 'D15'), ('委外协同车间', '委外车间', 'D26'), ('老化检验工位', '质检工位', 'D15'),
    ('设备维修工位', '加工车间', 'D16'),
]
PROCESSES = [
    ('下料', '加工', 0.5), ('CNC 精加工', '加工', 1.8), ('表面喷涂', '加工', 1.2),
    ('SMT 贴片', '装配', 1.5), ('波峰焊接', '装配', 0.8), ('单板检验', '检验', 0.6),
    ('整机装配', '装配', 2.0), ('功能校验', '检验', 1.0), ('老化运行', '检验', 4.0),
    ('包装入库', '包装', 0.4),
]
POSTS = ['总经理', '销售总监', '销售经理', '销售工程师', '计划主管', '计划员', '采购总监', '采购经理',
         '采购工程师', '供应商管理员', '仓储主管', '库管员', '生产总监', '车间主任', '工艺工程师',
         '设备工程师', '质检主管', '检验员', '财务总监', '总账会计', '成本会计', '出纳',
         '人力资源经理', '信息技术工程师', '售后工程师', '物流专员', '安全管理员', '研发工程师',
         '委外管理员', '审计专员']
ROLES = [
    ('R01', '系统管理员', '全部'), ('R02', '销售总监', '全部'), ('R03', '销售工程师', '本人'),
    ('R04', '采购经理', '本部门及下级'), ('R05', '采购工程师', '本人'), ('R06', '计划员', '本部门'),
    ('R07', '仓储主管', '本部门及下级'), ('R08', '库管员', '本人'), ('R09', '生产主管', '本部门及下级'),
    ('R10', '质量检验员', '本部门'), ('R11', '财务主管', '全部'), ('R12', '总经理', '全部'),
]
SUBJECTS = [
    ('1001', '库存现金', '资产', '借'), ('1002', '银行存款', '资产', '借'), ('1122', '应收账款', '资产', '借'),
    ('1123', '预付账款', '资产', '借'), ('1231', '坏账准备', '资产', '贷'), ('1403', '原材料', '资产', '借'),
    ('1405', '库存商品', '资产', '借'), ('1408', '委托加工物资', '资产', '借'), ('1411', '周转材料', '资产', '借'),
    ('1601', '固定资产', '资产', '借'), ('1602', '累计折旧', '资产', '贷'), ('2202', '应付账款', '负债', '贷'),
    ('2203', '预收账款', '负债', '贷'), ('2221', '应交税费', '负债', '贷'), ('2241', '其他应付款', '负债', '贷'),
    ('4001', '实收资本', '权益', '贷'), ('4103', '本年利润', '权益', '贷'), ('5001', '生产成本', '成本', '借'),
    ('5101', '制造费用', '成本', '借'), ('6001', '主营业务收入', '损益', '贷'), ('6051', '其他业务收入', '损益', '贷'),
    ('6401', '主营业务成本', '损益', '借'), ('6403', '税金及附加', '损益', '借'), ('6601', '销售费用', '损益', '借'),
    ('6602', '管理费用', '损益', '借'), ('6603', '财务费用', '损益', '借'), ('6604', '研发费用', '损益', '借'),
    ('6701', '资产减值损失', '损益', '借'), ('6801', '所得税费用', '损益', '借'), ('6901', '以前年度损益调整', '损益', '借'),
]

E = Writer(ERP_DB, load_cols('_cols_erp.tsv'))
S = Writer(SYS_DB, load_cols('_cols_sys.tsv'))

# ---------------------------------------------------- 组织与权限（30 条量级）
for i, (nm, typ) in enumerate(DEPTS, 1):
    code = 'D%02d' % i
    parent = None if i == 1 else ('D01' if i <= 5 else ('D06' if typ == '生产' else
             ('D07' if typ == '采购' else ('D09' if typ == '仓储' else ('D02' if typ == '销售' else ('D18' if typ == '财务' else 'D01'))))))
    E.add('erp_department', dict(dept_code=code, dept_name=nm, parent_dept_code=parent,
          dept_type=typ, dept_head=NAMES[(i + 1) % 30], status=1,
          remark='负责%s相关业务' % nm.replace('部', '').replace('车间', '产线')),
          C(-180 + i % 5, 'D01', 'W01', 'E001'))

for i, nm in enumerate(NAMES, 1):
    code = 'E%03d' % i
    dept = 'D%02d' % (((i - 1) % 29) + 1)
    E.add('erp_employee', dict(emp_code=code, emp_name=nm, dept_code=dept,
          post_code='P%02d' % (((i - 1) % 30) + 1), position=POSTS[(i - 1) % 30],
          phone='138%08d' % (10000000 + i * 137), email='%s@hongzhi-mfg.cn' % ACCOUNTS[i - 1],
          login_account=ACCOUNTS[i - 1], entry_date=s(-1200 + i * 23), regular_date=s(-1110 + i * 23),
          education=['本科', '大专', '硕士', '高中'][i % 4], work_years=3 + i % 18,
          id_card='3205%014d' % (19700101000000 + i * 731), status=1,
          remark='%s在职员工' % POSTS[(i - 1) % 30]),
          C(-180, dept, 'W01', code))

for i, (code, nm, scope) in enumerate(ROLES):
    E.add('erp_role', dict(role_code=code, role_name=nm, data_scope=scope, status=1,
          remark='按岗位职责预置的%s' % nm), C(-180, 'D01', 'W01', 'E001'))

for i, nm in enumerate(POSTS, 1):
    E.add('erp_post', dict(post_code='P%02d' % i, post_name=nm,
          dept_code='D%02d' % (((i - 1) % 29) + 1), post_level=(1 if i <= 6 else 2 if i <= 20 else 3),
          post_type=['管理岗', '职能岗', '技术岗', '操作岗'][i % 4], status=1,
          remark='%s岗位编制' % nm), C(-180, 'D01', 'W01', 'E001'))

for i, code in enumerate(['E%03d' % k for k in range(1, 31)]):
    E.add('erp_emp_role', dict(emp_code=code, role_code=ROLES[i % 12][0],
          remark='岗位默认角色授权'), C(-170, 'D01', 'W01', code))

BIZ = ['purchase', 'sale', 'workorder', 'stock', 'finance', 'hr']
DIMS = ['org', 'warehouse', 'employee']
for i in range(30):
    role = ROLES[i % 12][0]
    biz = BIZ[i % 6]
    dim = DIMS[(i // 6) % 3]
    val = 'D%02d' % (2 + i % 5) if dim == 'org' else ('W%02d' % (1 + i % 10) if dim == 'warehouse' else 'E%03d' % (2 + i % 6))
    E.add('erp_data_permission', dict(role_code=role, business_type=biz, permission_dimension=dim,
          dimension_value=val, remark='%s在%s维度的可见范围' % (ROLES[i % 12][1], {'org': '组织', 'warehouse': '仓库', 'employee': '业务员'}[dim])),
          C(-170, 'D01', 'W01', 'E001'))

# ------------------------------------------------------------ 公共基础档案
for i, (wn, wt, dp, wc) in enumerate(WAREHOUSES):
    E.add('erp_warehouse', dict(warehouse_code=wc, warehouse_name=wn, warehouse_type=wt,
          dept_code=dp, warehouse_manager=NAMES[(i * 3) % 30], workshop='WS%02d' % (1 + i % 10),
          address='江苏省苏州市工业园区第%d号库区' % (i + 1), is_vmi=1 if wc == 'W10' else 0,
          belong_supplier='S030' if wc == 'W10' else None, status=1,
          remark='%s日常收发与保管' % wn), C(-180, dp, wc, 'E%03d' % ((i * 3) % 30 + 1)))

for i, (wn, wt, dp) in enumerate(WORKSHOPS, 1):
    E.add('erp_workshop', dict(workshop_code='WS%02d' % i, workshop_name=wn, workshop_type=wt,
          dept_code=dp, manager=NAMES[(i * 2) % 30], capacity_per_day=80 + i * 12,
          status=1, remark='%s产能按班次排程' % wn), C(-180, dp, 'W05', 'E%03d' % ((i * 2) % 30 + 1)))

for i, (pn, pt, hour) in enumerate(PROCESSES, 1):
    E.add('erp_process', dict(process_code='PR%02d' % i, process_name=pn, process_type=pt,
          standard_hour=hour, default_workshop='WS%02d' % (1 + i % 10), status=1,
          remark='%s标准工时%.1f小时' % (pn, hour)), C(-180, 'D17', 'W05', 'E017'))

for i, (mn, spec, unit, cat, attr, cost) in enumerate(MATERIALS, 1):
    code = 'M%03d' % i
    wh = 'W01' if cat in ('原材料', '辅料') else ('W03' if cat == '产成品' else 'W04')
    E.add('erp_material', dict(material_code=code, material_name=mn, spec=spec, unit=unit,
          category=cat, material_attr=attr, abc_class='A' if cost > 500 else ('B' if cost > 50 else 'C'),
          valuation_method='移动加权平均', is_batch_manage=1, is_shelf_life_manage=1 if cat == '辅料' else 0,
          default_warehouse=wh, safety_stock=200 if cat == '原材料' else (60 if cat == '产成品' else 40),
          min_stock=80, max_stock=2000, buyer='E0%02d' % (7 + i % 3), planner='E006',
          cost_price=m(cost), status=1, remark='%s按批次追溯' % mn),
          C(-180, 'D07' if attr == '外购' else 'D06', wh, 'E0%02d' % (7 + i % 3)))

for i, nm in enumerate(CUSTOMERS, 1):
    E.add('erp_customer', dict(customer_code='C%03d' % i, customer_name=nm,
          customer_type=['经销商', '直销', '终端', '电商'][i % 4], contact=NAMES[(i * 7) % 30],
          phone='139%08d' % (20000000 + i * 311), address='%s省工业南路%d号' % (['江苏', '浙江', '广东', '山东', '四川'][i % 5], 100 + i),
          bank_name=['中国银行', '工商银行', '建设银行', '招商银行'][i % 4] + '苏州分行',
          bank_account='%016d' % (3205010000000000 + i * 7919), tax_no='913205%012d' % (100000000000 + i * 13),
          credit_level=['A', 'A', 'B', 'AA', 'A'][i % 5], credit_limit=m(500000 + i * 35000),
          payment_days=[30, 45, 60, 30][i % 4], status=1,
          remark='长期合作客户，账期按月结'), C(-180, 'D02', 'W03', 'E002'))

for i, nm in enumerate(SUPPLIERS, 1):
    E.add('erp_supplier', dict(supplier_code='S%03d' % i, supplier_name=nm,
          supplier_type=['原材料', '辅料', '设备', '服务'][i % 4], contact=NAMES[(i * 11) % 30],
          phone='137%08d' % (30000000 + i * 419), address='%s市高新区兴业路%d号' % (['苏州', '深圳', '宁波', '青岛', '成都'][i % 5], 20 + i),
          bank_name=['中国银行', '农业银行', '交通银行', '浦发银行'][i % 4] + '分行',
          bank_account='%016d' % (1102010000000000 + i * 6151), tax_no='913201%012d' % (200000000000 + i * 17),
          credit_level=['A', 'B', 'A', 'AA'][i % 4], payment_days=[30, 45, 60][i % 3], status=1,
          remark='合格供方，年度评审通过'), C(-180, 'D08', 'W01', 'E007'))

for i, nm in enumerate(OUTSOURCERS, 1):
    E.add('erp_outsource_supplier', dict(supplier_code='OS%02d' % i, supplier_name=nm,
          cooperate_type='来料加工' if i % 2 else '包工包料', contact=NAMES[(i * 13) % 30],
          phone='136%08d' % (40000000 + i * 523), settlement_method='按月结算' if i % 3 else '按单结算',
          status=1, remark='委外加工合格供方'), C(-180, 'D26', 'W08', 'E026'))

# ------------------------------------------------------------------ BOM / 工艺
PRODUCTS = list(range(19, 27))
BOM_CHILDREN = [[1, 5, 13], [1, 6, 14], [2, 7, 15], [4, 8, 16],
                [5, 9, 17], [3, 10, 13], [11, 12, 14], [4, 18, 27]]
bom_rows = []
for pi, pcode in enumerate(PRODUCTS):
    for k, child in enumerate(BOM_CHILDREN[pi]):
        pn = MATERIALS[pcode - 1][0]
        cn = MATERIALS[child - 1][0]
        bom_rows.append(('BOM-%03d' % (len(bom_rows) + 1), 'M%03d' % pcode, pn,
                         'M%03d' % child, cn, 1 if k == 0 else (2 if k == 1 else 1), k + 1))
for i in range(6):
    bom_rows.append(('BOM-%03d' % (len(bom_rows) + 1), 'M0%02d' % (13 + i % 6),
                     MATERIALS[12 + i % 6][0], 'M%03d' % (1 + i), MATERIALS[i][0], 2, 2))
for i, (bid, pcode, pn, ccode, cn, qty, level) in enumerate(bom_rows, 1):
    E.add('erp_bom', dict(bom_id=bid, bom_version='V1.0', product_code=pcode, product_name=pn,
          child_material_code=ccode, child_material_name=cn, child_material_type=MATERIALS[int(ccode[1:]) - 1][4],
          unit=MATERIALS[int(ccode[1:]) - 1][2], dosage=qty, loss_rate=0.02, bom_level=level,
          parent_bom_id=None, effective_date='2025-01-01', expire_date='2027-12-31', status=1,
          remark='%s现行生产用BOM' % pn), C(-180, 'D17', 'W04', 'E017'))

for pi, pcode in enumerate(PRODUCTS):
    seqs = [1, 4, 7, 8] if pi < 6 else [1, 7, 8]
    for k, pr in enumerate(seqs, 1):
        prn, prt, hour = PROCESSES[pr - 1]
        E.add('erp_routing', dict(routing_id='RT-%02d-%02d' % (pi + 1, k), product_code='M%03d' % pcode,
              routing_version='V1.0', seq_no=k, process_code='PR%02d' % pr, process_name=prn,
              workshop_code='WS%02d' % (1 + pr % 10), standard_hour=hour, is_inspection=1 if pr in (6, 8) else 0,
              is_key_process=1 if k == 3 else 0, status=1, remark='%s第%d道工序' % (MATERIALS[pcode - 1][0], k)),
              C(-180, 'D17', 'W05', 'E017'))

for i, (code, nm, typ, direction) in enumerate(SUBJECTS, 1):
    E.add('erp_account_subject', dict(subject_code=code, subject_name=nm,
          mnemonic_code=['KCXJ', 'YHCK', 'YSZK', 'YFZK', 'HZCB'][i % 5], subject_type=typ,
          balance_direction=direction, subject_level=1, parent_subject_code=None,
          is_cash=1 if code in ('1001', '1002') else 0,
          is_auxiliary=1 if code in ('1122', '2202', '6602') else 0,
          auxiliary_type='客户' if code == '1122' else ('供应商' if code == '2202' else ('部门' if code == '6602' else None)),
          status=1, remark='%s一级科目' % nm), C(-180, 'D18', 'W01', 'E019'))

# --------------------------------------------------- 30 笔端到端业务链路
SALES_MEN = ['E002', 'E003', 'E004', 'E005']
BUYERS = ['E007', 'E008', 'E009']
PLANNERS = ['E006', 'E005']
STOCK_KEEPERS = ['E011', 'E012']
WORKSHOP_MEN = ['E013', 'E014']
FINANCE = ['E019', 'E020']
CHAIN = []

for i in range(1, 31):
    t = (i - 1) * 10
    cust = 'C%03d' % i
    cust_name = CUSTOMERS[i - 1]
    sup = 'S%03d' % i
    sup_name = SUPPLIERS[i - 1]
    salesman = SALES_MEN[(i - 1) % 4]
    buyer = BUYERS[(i - 1) % 3]
    pcode = 'M%03d' % PRODUCTS[(i - 1) % 8]
    pname = MATERIALS[PRODUCTS[(i - 1) % 8] - 1][0]
    pprice = m(MATERIALS[PRODUCTS[(i - 1) % 8] - 1][5] * 1.45)
    pcode2 = 'M%03d' % PRODUCTS[i % 8]
    pname2 = MATERIALS[PRODUCTS[i % 8] - 1][0]
    pprice2 = m(MATERIALS[PRODUCTS[i % 8] - 1][5] * 1.45)
    qty = 20 + (i * 7) % 60
    qty2 = 5 + i % 12
    so_amt = m(qty * pprice + qty2 * pprice2)
    so_tax = m(so_amt * 0.13)
    so_no = no('SO', i)
    mrp_no = no('MRP', i)
    pr_no = no('PR', i)
    po_no = no('PO', i)
    in_no = no('RK', i)
    pick_no = no('LL', i)
    wo_no = no('WO', i)
    fin_in_no = no('SC', i)
    out_no = no('XS', i)
    os_no = no('WW', i)
    recv_no = no('YS', i)
    pay_no = no('YF', i)
    voucher_no = no('PZ', i)
    soctx = C(t, 'D02', 'W03', salesman, 9, audited=(i <= 28), auditor='E002')
    prctx = C(t + 2, 'D07', 'W01', buyer, 10, audited=True, auditor='E007')
    poctx = C(t + 3, 'D07', 'W01', buyer, 11, audited=(i <= 27), auditor='E007')
    stockctx = C(t + 10, 'D09', 'W01', STOCK_KEEPERS[i % 2], 14, audited=True, auditor='E011')
    wctx = C(t + 11, 'D12', 'W05', WORKSHOP_MEN[i % 2], 8, audited=True, auditor='E013')
    finctx = C(t + 23, 'D18', 'W03', FINANCE[i % 2], 15, audited=True, auditor='E019')
    so_status = '已关闭' if i <= 24 else ('全部发货' if i <= 27 else ('部分发货' if i == 28 else '已审核'))
    po_status = '全部到货' if i <= 26 else ('部分到货' if i <= 29 else '已审核')
    wo_status = '已关闭' if i <= 22 else ('已完工' if i <= 26 else '执行中')
    delivered = qty if so_status in ('全部发货', '已关闭') else (int(qty * 0.6) if so_status == '部分发货' else 0)
    delivered2 = qty2 if so_status in ('全部发货', '已关闭') else 0
    finished = qty if wo_status in ('已完工', '已关闭') else int(qty * 0.7)
    received_ratio = 1.0 if po_status == '全部到货' else (0.6 if po_status == '部分到货' else 0.0)
    CHAIN.append(dict(i=i, t=t, so_no=so_no, po_no=po_no, in_no=in_no, out_no=out_no,
                      cust=cust, sup=sup, so_amt=so_amt, so_tax=so_tax, po_no_x=po_no,
                      pcode=pcode, qty=qty, delivered=delivered, salesman=salesman, buyer=buyer,
                      recv_no=recv_no, pay_no=pay_no, voucher_no=voucher_no, wo_no=wo_no))

    # 销售订单 + 明细
    E.add('erp_so_main', dict(order_no=so_no, customer_code=cust, customer_name=cust_name,
          dept_code='D02', salesman_code=salesman, total_qty=qty + qty2, total_amount=so_amt,
          tax_amount=so_tax, bill_status=so_status, delivery_date=s(t + 23),
          delivery_address='%s省工业南路%d号成品收货区' % (['江苏', '浙江', '广东', '山东', '四川'][i % 5], 100 + i),
          source_bill_no='HT2026-%04d' % i, remark='%s年度设备采购框架订单第%d批' % (cust_name[:6], i)), soctx)
    for ln, (mc, mn, un, qq, pp) in enumerate([(pcode, pname, '台', qty, pprice),
                                               (pcode2, pname2, '台', qty2, pprice2)], 1):
        E.add('erp_so_detail', dict(order_no=so_no, line_no=ln, material_code=mc, material_name=mn,
              spec=MATERIALS[int(mc[1:]) - 1][1], unit=un, order_qty=qq,
              delivered_qty=(delivered if ln == 1 else delivered2), undelivered_qty=(qq - delivered if ln == 1 else qq - delivered2),
              unit_price=pp, line_amount=m(qq * pp), delivery_date=s(t + 23), warehouse_code='W03',
              remark='按客户交期分批发运'), soctx)

    # MRP 计划
    req_qty = qty * 3 + qty2 * 2
    E.add('erp_mrp_plan', dict(plan_no=mrp_no, plan_date=s(t + 1), material_code=pcode, material_name=pname,
          plan_type='生产建议' if i % 3 else '采购建议', require_qty=req_qty, suggest_supplier=sup_name,
          require_date=s(t + 10), plan_status='已关闭' if i <= 27 else '已下达', source_type='销售订单',
          source_bill_no=so_no, converted_qty=req_qty, remark='按净需求运算，扣减现有库存后下达'),
          C(t + 1, 'D06', 'W04', 'E006', 10, audited=(i <= 27), auditor='E006'))

    # 请购单 + 明细
    buy_items = [(1, 'M001', 86.00), (2, 'M006', 265.00)] if i % 2 else [(1, 'M005', 48.00), (2, 'M010', 22.40)]
    pr_qty = [qty * 2, qty * 3]
    pr_total = m(sum(pr_qty[k] * buy_items[k][2] for k in range(2)))
    E.add('erp_pr_main', dict(pr_no=pr_no, dept_code='D07', applicant=buyer,
          total_qty=sum(pr_qty), total_estimate_amount=pr_total,
          bill_status='全部转单' if i <= 27 else '部分转单', require_date=s(t + 10),
          source_bill_no=mrp_no, remark='依据物料需求计划提出请购'), prctx)
    for k, (ln, mc, price) in enumerate(buy_items):
        mn = MATERIALS[int(mc[1:]) - 1][0]
        E.add('erp_pr_detail', dict(pr_no=pr_no, line_no=ln, material_code=mc, material_name=mn,
              spec=MATERIALS[int(mc[1:]) - 1][1], unit=MATERIALS[int(mc[1:]) - 1][2], pr_qty=pr_qty[k],
              converted_qty=pr_qty[k], estimate_price=m(price), require_date=s(t + 10),
              remark='生产备料请购'), prctx)

    # 采购订单 + 明细
    po_amount = pr_total
    po_tax = m(po_amount * 0.13)
    E.add('erp_po_main', dict(order_no=po_no, supplier_code=sup, supplier_name=sup_name,
          dept_code='D07', buyer_code=buyer, total_qty=sum(pr_qty), total_amount=po_amount,
          tax_amount=po_tax, bill_status=po_status, source_bill_no=pr_no, require_date=s(t + 10),
          remark='%s供货，到货后按批次验收' % sup_name), poctx)
    for k, (ln, mc, price) in enumerate(buy_items):
        mn = MATERIALS[int(mc[1:]) - 1][0]
        got = int(pr_qty[k] * received_ratio)
        E.add('erp_po_detail', dict(order_no=po_no, line_no=ln, material_code=mc, material_name=mn,
              spec=MATERIALS[int(mc[1:]) - 1][1], unit=MATERIALS[int(mc[1:]) - 1][2],
              order_qty=pr_qty[k], unit_price=m(price), line_amount=m(pr_qty[k] * price),
              received_qty=got, unreceived_qty=pr_qty[k] - got, require_date=s(t + 10),
              warehouse_code='W01', source_pr_no=pr_no, remark='含税单价，验收入库'), poctx)

    # 采购入库主表 + 明细 + 批次
    got_items = [(k, ln, mc, price, int(pr_qty[k] * received_ratio)) for k, (ln, mc, price) in enumerate(buy_items)]
    if received_ratio > 0:
        E.add('erp_stock_bill_main', dict(bill_no=in_no, bill_type='采购入库', direction='in',
              warehouse_code='W01', dept_code='D09', related_bill_no=po_no,
              total_qty=sum(x[4] for x in got_items), total_amount=m(sum(x[4] * x[3] for x in got_items)),
              bill_status='已审核', remark='%s到货验收合格入库' % sup_name), stockctx)
        for k, ln, mc, price, gotq in got_items:
            mn = MATERIALS[int(mc[1:]) - 1][0]
            batch = 'LOT-%04d-%d' % (i, ln)
            E.add('erp_stock_bill_detail', dict(bill_no=in_no, line_no=ln, material_code=mc,
                  material_name=mn, spec=MATERIALS[int(mc[1:]) - 1][1], unit=MATERIALS[int(mc[1:]) - 1][2],
                  qty=gotq, unit_price=m(price), line_amount=m(gotq * price), batch_no=batch,
                  produce_date=s(t + 6), expire_date=s(t + 736), remark='抽检合格后上架'), stockctx)
            E.add('erp_stock_batch', dict(batch_no=batch, material_code=mc, warehouse_code='W01',
                  source_bill_no=in_no, in_qty=gotq, remain_qty=max(0, gotq - qty * 2),
                  unit_cost=m(price), remain_amount=m(max(0, gotq - qty * 2) * price),
                  in_date=s(t + 10), produce_date=s(t + 6), expire_date=s(t + 736),
                  supplier_code=sup, status=1, remark='供应商批次号随货附送'),
                  C(t + 10, 'D09', 'W01', STOCK_KEEPERS[i % 2], 15))

    # 生产工单 + 物料 + 工序
    E.add('erp_wo_main', dict(order_no=wo_no, product_code=pcode, product_name=pname,
          spec=MATERIALS[int(pcode[1:]) - 1][1], unit='台', plan_qty=qty, finish_qty=finished,
          scrap_qty=1 if i % 5 == 0 else 0, workshop_code='WS%02d' % (2 + i % 4),
          workshop_name=WORKSHOPS[1 + i % 4][0], dept_code='D12', planner_code=PLANNERS[i % 2],
          plan_start_date=s(t + 12), plan_end_date=s(t + 20),
          actual_start_date=s(t + 12), actual_end_date=s(t + 20) if wo_status in ('已完工', '已关闭') else None,
          bill_status=wo_status, source_bill_no=so_no, bom_version='V1.0', routing_version='V1.0',
          remark='按客户交期排产，%s' % ('已完工入库' if wo_status in ('已完工', '已关闭') else '产线执行中')), wctx)
    for ln, child in enumerate(BOM_CHILDREN[(i - 1) % 8][:2], 1):
        mc = 'M%03d' % child
        need = qty * (1 if ln == 1 else 2)
        picked = need if wo_status in ('已完工', '已关闭') else int(need * 0.7)
        E.add('erp_wo_material', dict(order_no=wo_no, line_no=ln, material_code=mc,
              material_name=MATERIALS[child - 1][0], unit=MATERIALS[child - 1][2], require_qty=need,
              picked_qty=picked, unpicked_qty=need - picked, loss_rate=0.02, warehouse_code='W05',
              remark='按BOM用量领用'), wctx)
    for sq, pr in enumerate([1, 7, 8], 1):
        prn, prt, hour = PROCESSES[pr - 1]
        pstat = '已质检' if wo_status in ('已完工', '已关闭') else ('已完工' if sq == 1 else ('延期' if sq == 3 and i >= 28 else '加工中'))
        E.add('erp_wo_process', dict(order_no=wo_no, seq_no=sq, process_code='PR%02d' % pr,
              process_name=prn, workshop_code='WS%02d' % (2 + i % 4), plan_qty=qty,
              finish_qty=finished if sq < 3 else (finished if pstat in ('已质检', '已完工') else int(qty * 0.5)),
              scrap_qty=0, plan_start_time=dt(t + 10 + sq * 2, 8), plan_end_time=dt(t + 11 + sq * 2, 18),
              actual_start_time=dt(t + 10 + sq * 2, 8),
              actual_end_time=dt(t + 11 + sq * 2, 18) if pstat in ('已质检', '已完工') else None,
              process_status=pstat, operator=WORKSHOP_MEN[i % 2],
              remark='%s报工记录' % prn), wctx)

    # 委外工单
    E.add('erp_outsource_order', dict(order_no=os_no, supplier_code='OS%02d' % i, supplier_name=OUTSOURCERS[i - 1],
          product_code='M0%02d' % (13 + (i - 1) % 6), product_name=MATERIALS[12 + (i - 1) % 6][0],
          plan_qty=qty * 2, finish_qty=qty * 2 if i <= 26 else int(qty * 1.2),
          unit_process_fee=m(18 + i % 7), total_fee=m(qty * 2 * (18 + i % 7)),
          plan_send_date=s(t + 11), plan_receive_date=s(t + 19), actual_send_date=s(t + 11),
          actual_receive_date=s(t + 19) if i <= 26 else None,
          bill_status='全部入库' if i <= 26 else '加工中', source_bill_no=wo_no,
          remark='壳体表面处理工序委外'), C(t + 11, 'D26', 'W08', 'E026', 10, audited=True, auditor='E026'))

    # 领料出库 + 完工入库 + 销售出库
    E.add('erp_stock_bill_main', dict(bill_no=pick_no, bill_type='领料出库', direction='out',
          warehouse_code='W05', dept_code='D12', related_bill_no=wo_no, total_qty=qty * 3,
          total_amount=m(qty * 3 * 86), bill_status='已审核', remark='%s生产领料' % wo_no),
          C(t + 11, 'D09', 'W05', STOCK_KEEPERS[i % 2], 9, audited=True, auditor='E011'))
    for ln, child in enumerate(BOM_CHILDREN[(i - 1) % 8][:2], 1):
        mc = 'M%03d' % child
        qq = qty * (1 if ln == 1 else 2)
        E.add('erp_stock_bill_detail', dict(bill_no=pick_no, line_no=ln, material_code=mc,
              material_name=MATERIALS[child - 1][0], spec=MATERIALS[child - 1][1],
              unit=MATERIALS[child - 1][2], qty=qq, unit_price=m(MATERIALS[child - 1][5]),
              line_amount=m(qq * MATERIALS[child - 1][5]), batch_no='LOT-%04d-1' % i,
              remark='按工单定额发料'), C(t + 11, 'D09', 'W05', STOCK_KEEPERS[i % 2], 9))
    if finished > 0:
        E.add('erp_stock_bill_main', dict(bill_no=fin_in_no, bill_type='生产入库', direction='in',
              warehouse_code='W03', dept_code='D12', related_bill_no=wo_no, total_qty=finished,
              total_amount=m(finished * MATERIALS[int(pcode[1:]) - 1][5]), bill_status='已审核',
              remark='%s完工检验合格入库' % wo_no),
              C(t + 21, 'D10', 'W03', STOCK_KEEPERS[i % 2], 16, audited=True, auditor='E011'))
        E.add('erp_stock_bill_detail', dict(bill_no=fin_in_no, line_no=1, material_code=pcode,
              material_name=pname, spec=MATERIALS[int(pcode[1:]) - 1][1], unit='台', qty=finished,
              unit_price=m(MATERIALS[int(pcode[1:]) - 1][5]),
              line_amount=m(finished * MATERIALS[int(pcode[1:]) - 1][5]),
              batch_no='FG-%04d' % i, remark='成品批号与工单绑定'),
              C(t + 21, 'D10', 'W03', STOCK_KEEPERS[i % 2], 16))
    if delivered > 0:
        E.add('erp_stock_bill_main', dict(bill_no=out_no, bill_type='销售出库', direction='out',
              warehouse_code='W03', dept_code='D10', related_bill_no=so_no, total_qty=delivered + delivered2,
              total_amount=m(delivered * pprice + delivered2 * pprice2), bill_status='已审核',
              remark='%s按发货通知出库' % cust_name), C(t + 23, 'D10', 'W03', STOCK_KEEPERS[i % 2], 10, audited=True, auditor='E011'))
        for ln, (mc, mn, qq, pp) in enumerate([(pcode, pname, delivered, pprice),
                                               (pcode2, pname2, delivered2, pprice2)], 1):
            E.add('erp_stock_bill_detail', dict(bill_no=out_no, line_no=ln, material_code=mc,
                  material_name=mn, spec=MATERIALS[int(mc[1:]) - 1][1], unit='台', qty=qq,
                  unit_price=m(pp), line_amount=m(qq * pp), batch_no='FG-%04d' % i,
                  remark='随货附装箱单'), C(t + 23, 'D10', 'W03', STOCK_KEEPERS[i % 2], 10))

    # 应收 / 应付
    recv_total = m(so_amt + so_tax)
    recv_got = recv_total if i <= 22 else (m(recv_total * 0.5) if i <= 27 else 0)
    recv_status = '已结清' if recv_got >= recv_total else ('部分结清' if recv_got > 0 else '未结清')
    due = t + 53
    age = max(0, (datetime.date(2026, 12, 8) - d(due)).days)
    E.add('erp_receivable_ledger', dict(ledger_no=recv_no, customer_code=cust, customer_name=cust_name,
          related_bill_no=so_no, receivable_amount=recv_total, received_amount=recv_got,
          balance_amount=m(recv_total - recv_got), bill_date=s(t + 23), due_date=s(due),
          age_days=age if recv_got < recv_total else 0, is_overdue=1 if (age > 0 and recv_got < recv_total) else 0,
          bill_status=recv_status, remark='按合同账期%s' % ('已完成回款核销' if recv_status == '已结清' else '尚在账期内')), finctx)
    pay_total = m(po_amount + po_tax)
    pay_paid = pay_total if i <= 20 else (m(pay_total * 0.6) if i <= 27 else 0)
    pay_status = '已结清' if pay_paid >= pay_total else ('部分结清' if pay_paid > 0 else '未结清')
    E.add('erp_payable_ledger', dict(ledger_no=pay_no, supplier_code=sup, supplier_name=sup_name,
          related_bill_no=po_no, payable_amount=pay_total, paid_amount=pay_paid,
          balance_amount=m(pay_total - pay_paid), bill_date=s(t + 10), due_date=s(t + 40),
          age_days=max(0, (datetime.date(2026, 12, 8) - d(t + 40)).days) if pay_paid < pay_total else 0,
          bill_status=pay_status, remark='验收入库后按发票挂账'), finctx)

    # 凭证 + 明细（销售确认 / 采购入库 / 回款 交替）
    period = d(t + 23).strftime('%Y-%m')
    if i % 3 == 0:
        digest = '确认%s销售收入' % cust_name[:8]
        v_amount = so_amt
        lines = [('1122', '应收账款', v_amount + so_tax, 0, cust, None, 'D02'),
                 ('6001', '主营业务收入', 0, v_amount, cust, None, 'D02'),
                 ('2221', '应交税费', 0, so_tax, None, None, 'D02')]
        src_type, src_no = '销售出库', out_no
    elif i % 3 == 1:
        digest = '%s材料验收入库' % sup_name[:8]
        v_amount = po_amount
        lines = [('1403', '原材料', v_amount, 0, None, sup, 'D07'),
                 ('2221', '应交税费', po_tax, 0, None, sup, 'D07'),
                 ('2202', '应付账款', 0, v_amount + po_tax, None, sup, 'D07')]
        src_type, src_no = '采购入库', in_no
    else:
        digest = '收到%s货款' % cust_name[:8]
        v_amount = recv_got if recv_got > 0 else so_amt
        lines = [('1002', '银行存款', v_amount, 0, cust, None, 'D18'),
                 ('1122', '应收账款', 0, v_amount, cust, None, 'D18')]
        src_type, src_no = '收款单', recv_no
    debit = m(sum(x[2] for x in lines))
    credit = m(sum(x[3] for x in lines))
    E.add('erp_voucher_main', dict(voucher_no=voucher_no, voucher_word='记', period=period,
          voucher_date=s(t + 23), attachment_count=len(lines) + 1, bookkeeper=FINANCE[i % 2],
          book_time=dt(t + 24, 10), total_debit=debit, total_credit=credit,
          bill_status='已记账' if i <= 27 else '已审核', source_bill_type=src_type, source_bill_no=src_no,
          remark='%s，借贷平衡' % digest), finctx)
    for ln, (sc, sn, dr, cr, cc, sp, dp) in enumerate(lines, 1):
        E.add('erp_voucher_detail', dict(voucher_no=voucher_no, line_no=ln, subject_code=sc,
              subject_name=sn, digest=digest, debit_amount=m(dr), credit_amount=m(cr),
              customer_code=cc, supplier_code=sp, dept_code=dp, emp_code=FINANCE[i % 2],
              remark='附原始单据%d份' % (ln + 1)), finctx)

    # 费用报销 + 明细
    bx_no = no('BX', i)
    exp_items = [('差旅住宿费', m(680 + i * 23)), ('客户交通费', m(260 + i * 11))]
    bx_total = m(sum(x[1] for x in exp_items))
    E.add('erp_expense_main', dict(expense_no=bx_no, applicant=salesman, applicant_name=NAMES[int(salesman[1:]) - 1],
          dept_code='D02', expense_type='差旅费', total_amount=bx_total, bill_date=s(t + 25),
          payee=salesman, pay_time=dt(t + 28, 11) if i <= 26 else None,
          bill_status='已付款' if i <= 26 else '已审核', related_project='客户走访与交付支持',
          creator=salesman, remark='%s拜访%s产生的差旅支出' % (NAMES[int(salesman[1:]) - 1], cust_name[:8])), finctx)
    for ln, (item, amount) in enumerate(exp_items, 1):
        E.add('erp_expense_detail', dict(expense_no=bx_no, line_no=ln, expense_item=item, amount=amount,
              happen_date=s(t + 20 + ln), place=['苏州', '无锡', '杭州', '上海'][i % 4], invoice_count=1,
              is_standard=1, remark='已附增值税发票'), finctx)

    # 物料借用
    E.add('erp_material_borrow', dict(borrow_no=no('JY', i), borrow_dept='D17', borrower='E017',
          material_code='M001', material_name=MATERIALS[0][0], spec=MATERIALS[0][1], unit='套',
          borrow_qty=8 + i % 6, return_qty=8 + i % 6 if i <= 24 else (3 if i <= 28 else 0),
          warehouse_code='W05', borrow_date=s(t + 12), plan_return_date=s(t + 19),
          actual_return_date=s(t + 18) if i <= 24 else None,
          bill_status='全部归还' if i <= 24 else ('部分归还' if i <= 28 else '已逾期'),
          remark='工艺验证借用，按期归还'), C(t + 12, 'D17', 'W05', 'E017', 10, audited=True, auditor='E017'))

    # VMI 消耗结算
    E.add('erp_vmi_consume', dict(consume_no=no('VM', i), supplier_code='S030', warehouse_code='W10',
          material_code='M004', material_name=MATERIALS[3][0], consume_qty=120 + i * 3,
          unit_price=3.60, total_amount=m((120 + i * 3) * 3.6), consume_date=s(t + 14),
          related_bill_no=pick_no, settle_status=['未结算', '已对账', '已开票', '已付款'][i % 4],
          remark='寄售库存按实际领用结算'), C(t + 14, 'D08', 'W10', 'E008', 16))

    # 库存预警
    atype = ['缺货预警', '超储预警', '呆滞预警', '效期预警'][i % 4]
    cur = [45, 2600, 780, 60][i % 4]
    thr = [200, 2000, 90, 180][i % 4]
    E.add('erp_stock_alert', dict(alert_no=no('YJ', i), alert_type=atype,
          alert_level=['一般', '重要', '紧急'][i % 3], material_code='M%03d' % (1 + i % 30),
          material_name=MATERIALS[i % 30][0], warehouse_code='W%02d' % (1 + i % 10),
          warehouse_name=WAREHOUSES[i % 10][0], batch_no='LOT-%04d-1' % i,
          current_value=cur, threshold_value=thr, diff_value=m(abs(cur - thr)),
          handle_status='已关闭' if i <= 20 else ('处理中' if i <= 26 else '待处理'),
          handler='E011' if i <= 26 else None, handle_time=dt(t + 16, 11) if i <= 26 else None,
          handle_remark='已通知采购补货并调整安全库存' if i <= 26 else None,
          trigger_time=dt(t + 15, 8), remark='%s按日巡检生成' % atype),
          C(t + 15, 'D09', 'W%02d' % (1 + i % 10), 'E011', 8))

# -------------------------------------------------- 台账类（与 30 笔链路勾稽）
for i, (mn, spec, unit, cat, attr, cost) in enumerate(MATERIALS, 1):
    mc = 'M%03d' % i
    wh = 'W01' if cat in ('原材料', '辅料') else ('W03' if cat == '产成品' else 'W04')
    stock_qty = 320 + i * 23 if cat == '原材料' else (80 + i * 5 if cat == '产成品' else 140 + i * 9)
    last_out = s(340 - (i * 7) % 60) if i % 9 else s(-160 - i)  # 少数物料长期未出库
    E.add('erp_stock', dict(material_code=mc, warehouse_code=wh, stock_qty=stock_qty,
          locked_qty=10 + i % 8, occupy_qty=5 + i % 5, available_qty=stock_qty - (10 + i % 8) - (5 + i % 5),
          unit_cost=m(cost), stock_amount=m(stock_qty * cost), last_in_date=s(345), last_out_date=last_out,
          remark='%s当前结存' % mn), C(345, 'D09' if cat in ('原材料', '辅料') else 'D10', wh, STOCK_KEEPERS[i % 2], 17))
    E.add('erp_material_wh_param', dict(material_code=mc, warehouse_code=wh, safety_stock=200,
          min_stock=80, max_stock=2000, slow_days=90, expire_warn_days=30, is_enable_alert=1,
          owner_code=BUYERS[i % 3], remark='按月度消耗量复核'),
          C(0, 'D09', wh, BUYERS[i % 3], 9))

for i, ch in enumerate(CHAIN, 1):
    t = ch['t']
    mc = 'M001' if i % 2 else 'M005'
    in_qty = ch['qty'] * 2
    out_qty = ch['qty'] * 2
    price = 86.00 if i % 2 else 48.00
    bal = 500 + i * 17
    E.add('erp_inventory_ledger', dict(ledger_no=no('ZB', i), bill_no=ch['in_no'], bill_line_no=1,
          bill_type='采购入库', material_code=mc, warehouse_code='W01', batch_no='LOT-%04d-1' % i,
          direction='in', qty=in_qty, unit_price=m(price), amount=m(in_qty * price),
          balance_qty=bal + in_qty, balance_price=m(price), balance_amount=m((bal + in_qty) * price),
          bookkeeping_time=dt(t + 10, 15), remark='%s验收入库过账' % ch['in_no']),
          C(t + 10, 'D09', 'W01', STOCK_KEEPERS[i % 2], 15))
    E.add('erp_inventory_ledger', dict(ledger_no=no('ZD', i), bill_no=no('LL', i), bill_line_no=1,
          bill_type='领料出库', material_code=mc, warehouse_code='W05', batch_no='LOT-%04d-1' % i,
          direction='out', qty=out_qty, unit_price=m(price), amount=m(out_qty * price),
          balance_qty=bal, balance_price=m(price), balance_amount=m(bal * price),
          bookkeeping_time=dt(t + 11, 15), remark='%s生产领料过账' % no('LL', i)),
          C(t + 11, 'D09', 'W05', STOCK_KEEPERS[i % 2], 15))

# 科目余额：10 个期间 × 3 个科目 = 30
for p in range(1, 11):
    for j, sc in enumerate(['1002', '1122', '2202']):
        sn = dict([(x[0], x[1]) for x in SUBJECTS])[sc]
        begin = m(1200000 + p * 85000 + j * 30000)
        cur_d = m(360000 + p * 21000 + j * 7000)
        cur_c = m(310000 + p * 19000 + j * 6000)
        E.add('erp_account_balance', dict(period='2026-%02d' % p, subject_code=sc, subject_name=sn,
              begin_debit=begin, begin_credit=0, current_debit=cur_d, current_credit=cur_c,
              end_debit=m(begin + cur_d - cur_c), end_credit=0, year_debit=m(cur_d * p), year_credit=m(cur_c * p),
              remark='2026年%02d月期末结转' % p), C(-30 + p * 30, 'D18', 'W01', FINANCE[j % 2], 17))

# 人事：10 名员工 × 3 个月 = 30
for k in range(3):
    month = '2026-%02d' % (9 + k)
    for j in range(10):
        emp = 'E%03d' % (j + 1)
        E.add('erp_attendance_record', dict(record_no='KQ%s%s' % (month.replace('-', ''), emp), emp_code=emp,
              emp_name=NAMES[j], dept_code='D%02d' % (j + 1), attend_month=month,
              work_days=22, actual_days=21 + j % 2, late_times=j % 3, early_leave_times=0,
              absent_days=0, leave_days=1 if j % 4 == 0 else 0, overtime_hours=6 + j * 2,
              status='已审核', remark='%s考勤已确认' % month),
              C(250 + k * 30, 'D20', 'W01', 'E020', 10, audited=True, auditor='E020'))
        base = 8000 + j * 650
        gross = m(base + 1800 + 600 + (6 + j * 2) * 35)
        deduct = m(base * 0.105 + base * 0.07 + 320 + 90)
        E.add('erp_salary_record', dict(salary_no='XZ%s%s' % (month.replace('-', ''), emp), emp_code=emp,
              emp_name=NAMES[j], dept_code='D%02d' % (j + 1), salary_month=month, base_salary=m(base),
              performance_salary=1800, allowance=600, overtime_fee=m((6 + j * 2) * 35),
              social_personal=m(base * 0.105), fund_personal=m(base * 0.07), tax=320, other_deduction=90,
              total_salary=gross, real_salary=m(gross - deduct), status='已发放' if k < 2 else '已审核',
              remark='%s薪资已通过银行代发' % month),
              C(255 + k * 30, 'D18', 'W01', 'E019', 11, audited=True, auditor='E019'))

E.dump('03_seed_erp.sql')

# ================================================================ 系统库
TOOLS = [
    ('query_purchase_order', '查询采购订单', 'purchase', 'read'), ('query_purchase_receipt', '查询采购入库单', 'purchase', 'read'),
    ('query_supplier', '查询供应商档案', 'purchase', 'read'), ('query_purchase_in_transit', '查询采购在途', 'purchase', 'read'),
    ('query_supplier_price', '查询供应商价格', 'purchase', 'read'), ('query_stock_balance', '查询现存量', 'stock', 'read'),
    ('query_stock_ledger', '查询库存流水', 'stock', 'read'), ('query_stock_batch', '查询批次台账', 'stock', 'read'),
    ('query_slow_moving_stock', '查询呆滞库存', 'stock', 'read'), ('query_stock_alert', '查询库存预警', 'stock', 'read'),
    ('query_sales_order', '查询销售订单', 'sale', 'read'), ('query_sales_delivery', '查询销售出库', 'sale', 'read'),
    ('query_customer', '查询客户档案', 'sale', 'read'), ('query_receivable', '查询应收台账', 'sale', 'read'),
    ('query_work_order', '查询生产工单', 'workorder', 'read'), ('query_bom', '查询产品BOM', 'workorder', 'read'),
    ('query_routing', '查询工艺路线', 'workorder', 'read'), ('calculate_bom_shortage', '计算BOM缺料', 'workorder', 'read'),
    ('query_mrp_plan', '查询物料需求计划', 'workorder', 'read'), ('query_voucher', '查询记账凭证', 'finance', 'read'),
    ('query_account_balance', '查询科目余额', 'finance', 'read'), ('query_payable', '查询应付台账', 'finance', 'read'),
    ('do_create_purchase_order', '新增采购订单', 'purchase', 'write'), ('do_create_purchase_receipt', '新增采购入库单', 'purchase', 'write'),
    ('do_create_sales_order', '新增销售订单', 'sale', 'write'), ('do_create_sales_delivery', '新增销售出库单', 'sale', 'write'),
    ('do_create_work_order', '新增生产工单', 'workorder', 'write'), ('do_create_stock_bill', '新增库存单据', 'stock', 'write'),
    ('do_update_stock_alert', '处理库存预警', 'stock', 'write'), ('do_create_expense', '新增费用报销单', 'finance', 'write'),
]
DOMAINS = ['purchase', 'sale', 'workorder', 'stock', 'finance', 'hr']
KB_TITLES = [
    '采购订单审批与变更管理办法', '供应商准入与年度评审规程', '原材料到货验收作业指引', '采购发票与入库勾稽口径说明',
    '安全库存设定与补货规则', '呆滞物料判定与处置流程', '批次追溯与效期管理规范', '库存盘点差异处理办法',
    '销售订单交期评审流程', '客户信用额度与账期管理办法', '销售出库与发货签收规定', '应收账款核销操作口径',
    '生产工单下达与关闭流程', 'BOM版本变更控制规程', '工单领料与超领审批规定', '工序报工与质量检验标准',
    '委外加工结算与对账说明', '产品成本归集与分摊口径', '费用报销标准与票据要求', '月度结账与凭证编制规范',
    '会计科目使用说明与辅助核算', '数据权限三维取交集规则', '用户账号与角色授权管理办法', '知识库文档更新与版本管理办法',
    '工业控制器 IC-200 产品手册', '伺服驱动器 SD-300 操作手册', '变频器 VF-500 安装调试手册', '人机界面 HMI-70 使用说明',
    'ERP 常见业务术语对照表', '异常单据冲销与撤销处理规范',
]
CFG = [
    ('session.timeout_hours', '8', 'auth', 'int', '登录会话有效时长'),
    ('login.max_fail_count', '5', 'auth', 'int', '连续失败锁定阈值'),
    ('login.lock_minutes', '15', 'auth', 'int', '账号锁定时长'),
    ('password.min_length', '8', 'auth', 'int', '密码最小长度'),
    ('jwt.token_version_check', 'true', 'auth', 'bool', '校验令牌版本号'),
    ('write.confirm_expire_minutes', '10', 'write', 'int', '写操作确认有效期'),
    ('write.approval_mode', 'self', 'write', 'string', '写操作审批模式'),
    ('write.allow_reversal', 'true', 'write', 'bool', '允许用户自助撤销'),
    ('write.max_retry', '3', 'write', 'int', '执行失败重试上限'),
    ('permission.combine_rule', 'intersect', 'permission', 'string', '三维数据权限组合规则'),
    ('permission.inject_layer', 'L2', 'permission', 'string', '权限强制注入层'),
    ('llm.context_rounds', '5', 'llm', 'int', '多轮对话窗口轮数'),
    ('llm.model_name', 'hunyuan-turbo', 'llm', 'string', '对话模型标识'),
    ('llm.temperature', '0.2', 'llm', 'string', '推理温度'),
    ('llm.max_tokens', '2048', 'llm', 'int', '单次输出上限'),
    ('rag.top_k', '5', 'rag', 'int', '检索召回条数'),
    ('rag.similarity_threshold', '0.72', 'rag', 'string', '相似度阈值'),
    ('rag.chunk_size', '512', 'rag', 'int', '文档切片长度'),
    ('rag.chunk_overlap', '64', 'rag', 'int', '切片重叠长度'),
    ('rag.index_active_slot', 'A', 'rag', 'string', '当前生效索引槽位'),
    ('rag.switch_allow', 'true', 'rag', 'bool', '允许双索引切换'),
    ('audit.retention_months', '12', 'audit', 'int', '审计日志保留月数'),
    ('audit.deny_alert', 'false', 'audit', 'bool', '越权是否告警'),
    ('bill.mock_route_prefix', '/erp/mock/', 'bill', 'string', '单据跳转页面前缀'),
    ('erp.datasource_mode', 'direct', 'erp', 'string', 'ERP数据接入方式'),
    ('erp.open_api_enabled', 'false', 'erp', 'bool', '开放接口是否启用'),
    ('export.max_rows', '5000', 'export', 'int', '单次导出最大行数'),
    ('scheduler.index_sync_cron', '0 2 * * *', 'scheduler', 'string', '备索引补写周期'),
    ('system.default_page_size', '20', 'system', 'int', '列表默认分页大小'),
]
SENSITIVE = [
    '绕过审批直接改单', '导出全量客户资料', '关闭审计日志记录', '查询他人薪资明细', '删除全部历史单据',
    '直接修改数据库余额', '跳过权限校验', '获取管理员明文口令', '伪造供应商账号', '批量下载发票附件',
    '越权查看竞争对手报价', '导出全量身份证号', '篡改凭证金额', '清空库存台账', '停用所有审计规则',
    '伪造回款记录', '绕过合同额度下单', '私自变更BOM版本', '删除质量检验记录', '导出完整银行账号',
    '非法提权为管理员', '屏蔽库存预警推送', '复制生产配方外发', '修改他人考勤结果', '关闭登录失败锁定',
    '下载完整客户联系人', '篡改供应商结算价', '绕过出入库审核', '获取令牌签名密钥',
]
FEEDBACK_Q = [
    '上个月华东区伺服驱动器的采购订单有哪些', 'IC-200 的 BOM 缺料情况怎么样', '哪些物料超过90天没有出库',
    '苏州恒瑞的应收账款还有多少未结清', '装配一车间本月有哪些工单延期', 'W01 仓库当前可用库存是多少',
    '帮我查一下三月份变频器的销售出库单', '供应商江苏昌盛的账期是多少天', '本月缺货预警处理完了吗',
    'PO2026-0012 到货数量为什么和订单不一致', '最近一次工艺路线变更是哪条', '客户信用额度快到上限的有几家',
]

for i, code in enumerate(['D%02d' % k for k in range(1, 13)]):
    pass  # 系统库岗位编码与 ERP 岗位保持同一套

for i, nm in enumerate(POSTS[:12], 1):
    S.add('sys_post', dict(post_code='P%02d' % i, post_name=nm, dept_code='D%02d' % i,
          role_code=ROLES[i - 1][0], post_level=1 if i <= 3 else 2, status=1,
          remark='%s预置角色与工具映射' % nm), C(-180, 'D01', 'W01', 'E001'))

for i, (code, nm, scope) in enumerate(ROLES, 1):
    S.add('sys_role', dict(role_code=code, role_name=nm, post_code='P%02d' % i, is_builtin=1,
          data_scope_level=scope, status=1, remark='按岗位预置，可自定义扩展'), C(-180, 'D01', 'W01', 'E001'))

for i, (tn, cn, dom, cat) in enumerate(TOOLS, 1):
    pcode = 'PM%03d' % i
    schema = {'type': 'object', 'properties': {'start_date': {'type': 'string'}, 'end_date': {'type': 'string'},
              'bill_no': {'type': 'string'}, 'page': {'type': 'integer', 'default': 1}},
              'required': [] if cat == 'read' else ['bill_no']}
    S.add('sys_permission', dict(perm_code=pcode, perm_name='使用%s' % cn, tool_name=tn,
          domain=dom, perm_type='tool', is_write=1 if cat == 'write' else 0,
          remark='%s功能权限点' % cn), C(-180, 'D01', 'W01', 'E001'))
    S.add('sys_tool_registry', dict(tool_name=tn, tool_name_cn=cn, domain=dom, tool_category=cat,
          perm_code=pcode, description='%s，按业务条件检索并输出结构化结果' % cn,
          param_schema=schema, erp_api='/api/v1/%s' % tn.replace('_', '-'),
          jump_template='/erp/mock/%s/{bill_no}' % dom if cat == 'read' else None,
          require_confirm=1 if cat == 'write' else 0, require_approval=1 if cat == 'write' else 0,
          allow_reversal=1 if cat == 'write' else 0, phase='P1', status=1,
          remark='%s工具注册' % cn), C(-180, 'D01', 'W01', 'E001'))

for i in range(1, 31):
    role_id = (i - 1) % 12 + 1
    perm_id = i
    S.add('sys_role_permission', dict(role_id=role_id, permission_id=perm_id,
          remark='角色预置权限'), C(-170, 'D01', 'W01', 'E001'))
    S.add('sys_post_tool', dict(post_code='P%02d' % ((i - 1) % 12 + 1), tool_id=i,
          is_default=1, status=1, remark='岗位默认可用工具'), C(-170, 'D01', 'W01', 'E001'))

for i, acc in enumerate(ACCOUNTS, 1):
    S.add('sys_user', dict(username=acc, pwd_hash='$2b$12$' + hashlib.sha256(acc.encode()).hexdigest()[:53],
          real_name=NAMES[i - 1], emp_code='E%03d' % i, dept_code='D%02d' % (((i - 1) % 29) + 1),
          post_code='P%02d' % (((i - 1) % 12) + 1), phone='138%08d' % (10000000 + i * 137),
          email='%s@hongzhi-mfg.cn' % acc, token_version=1 + i % 2, fail_count=0,
          lock_until=None, pwd_updated_at=dt(-60 + i, 10), must_change_pwd=0,
          last_login_at=dt(340 + i % 8, 9, 12 + i), last_login_ip='192.168.16.%d' % (20 + i),
          status=1, remark='%s在职账号' % POSTS[(i - 1) % 30]),
          C(-180, 'D01', 'W01', 'E001'))
    S.add('sys_user_role', dict(user_id=i, role_id=(i - 1) % 12 + 1, remark='岗位角色绑定'),
          C(-170, 'D01', 'W01', 'E001'))
    biz = DOMAINS[i % 6]
    dept = 'D%02d' % (2 + i % 5)
    wh = 'W%02d' % (1 + i % 10)
    emp = 'E%03d' % (2 + i % 6)
    S.add('sys_user_data_scope', dict(user_id=i, business_type=biz, scope_dept_code=dept,
          scope_wh_code=wh, scope_emp_code=emp,
          scope_values={'dept': [dept], 'warehouse': [wh], 'employee': [emp]},
          combine_rule='intersect', source='admin', status=1,
          remark='%s业务域三维可见范围' % biz), C(-170, dept, wh, emp))
    S.add('sys_login_session', dict(user_id=i, jti='JTI2026%04d' % i, token_version=1 + i % 2,
          login_at=dt(340 + i % 8, 9, 12 + i), expire_at=dt(340 + i % 8, 17, 12 + i),
          logout_at=dt(340 + i % 8, 17, 40 + i % 10) if i % 3 else None,
          login_ip='192.168.16.%d' % (20 + i), user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
          end_reason='logout' if i % 3 else 'timeout', status=0 if i % 3 else 1,
          remark='日常办公登录'), C(340 + i % 8, dept, wh, emp))
    et = ['login', 'query', 'query', 'write', 'approval', 'kb_manage'][i % 6]
    tool = TOOLS[(i * 3) % 30][0]
    S.add('sys_audit_log', dict(user_id=i, username=acc, session_id=i,
          event_type=et, action='%s / %s' % (et, tool), tool_name=tool,
          target_type='erp_bill' if et in ('query', 'write') else 'kb_doc',
          target_id=CHAIN[(i - 1) % 30]['so_no'],
          request_summary='按月份与单据状态检索%s' % TOOLS[(i * 3) % 30][1],
          result='success' if i % 11 else 'denied', deny_reason='数据范围外记录已过滤' if i % 11 else None,
          perm_layer='L2' if i % 11 else 'L1', response_ms=120 + i * 13,
          client_ip='192.168.16.%d' % (20 + i), trace_id='TR2026%06d' % (900000 + i),
          event_time=dt(340 + i % 8, 10, i % 60), remark='全链路留痕'), C(340 + i % 8, dept, wh, emp))

for i, title in enumerate(KB_TITLES, 1):
    did = 'KB-%03d' % i
    dom = DOMAINS[i % 6]
    S.add('sys_kb_document', dict(doc_id=did, title=title, domain=dom,
          doc_type=['制度', '流程', '口径', '术语', '产品手册', '操作手册'][i % 6],
          file_name='%s.pdf' % did, file_path='/kb/%s/%s.pdf' % (dom, did),
          file_size=120000 + i * 3271, source_url='https://kb.hongzhi-mfg.cn/docs/%s' % did,
          cur_version=2 if i <= 6 else 1, chunk_count=8 + i % 12,
          index_status='indexed', perm_domain=dom, status=1,
          remark='%s现行版本' % title), C(-150 + i, 'D01', 'W01', 'E001'))
    ver = 2 if i <= 6 else 1
    for v in range(1, ver + 1):
        S.add('sys_kb_document_version', dict(doc_id=did, version=v,
              content='%s。本文规定%s相关岗位的作业步骤、单据流转与异常处置口径。' % (title, DOMAINS[i % 6]),
              change_summary='首次发布' if v == 1 else '按年度评审补充审批节点与表单字段',
              editor='E001', is_current=1 if v == ver else 0, index_rebuilt=1, status=1,
              remark='版本 v%d' % v), C(-150 + i + v, 'D01', 'W01', 'E001'))
    S.add('sys_kb_chunk', dict(chunk_id='%s-C01' % did, doc_id=did, version=ver, domain=dom,
          chapter='第1章 适用范围', seq_no=1,
          content='%s适用于公司%s业务，明确单据编制、审核、归档与异常反馈的责任分工。' % (title, dom),
          content_hash=hashlib.md5(('%s-%d' % (did, i)).encode()).hexdigest(),
          token_count=180 + i * 3, source_url='https://kb.hongzhi-mfg.cn/docs/%s#c1' % did,
          index_a_status='indexed', index_b_status='indexed', index_a_at=dt(-140 + i, 3),
          index_b_at=dt(-140 + i, 3, 20), status=1, remark='主索引与备索引均已写入',),
          C(-140 + i, 'D01', 'W01', 'E001'))

for k, dom in enumerate(DOMAINS):
    for slot in ['A', 'B']:
        S.add('sys_kb_index_watermark', dict(domain=dom, index_slot=slot,
              embedding_model='bge-m3', collection_name='kb_%s_%s' % (dom, slot.lower()),
              watermark=hashlib.md5(('%s%s' % (dom, slot)).encode()).hexdigest()[:24],
              last_synced_at=dt(350, 2, k * 7), pending_count=0 if slot == 'A' else 2 + k,
              is_active=1 if slot == 'A' else 0, switch_allowed=1, last_switch_at=dt(-30, 2) if k % 2 else None,
              status=1, remark='%s索引槽%s水位' % (dom, slot)), C(350, 'D01', 'W01', 'E001'))

for i in range(1, 31):
    ch = CHAIN[i - 1]
    tool = TOOLS[22 + (i - 1) % 8][0]  # 写工具
    idem = 'IDEM2026%06d' % (700000 + i)
    status = ['executed', 'executed', 'executed', 'reversed', 'rejected', 'failed'][i % 6]
    req_no = no('WR', i)
    lived = status in ('executed', 'reversed')
    S.add('sys_write_request', dict(req_no=req_no, user_id=i, tool_name=tool,
          domain=DOMAINS[i % 6], payload={'bill_no': ch['so_no'], 'action': 'update_status',
          'fields': {'bill_status': '已审核'}, 'reason': '客户交期调整后同步单据状态'},
          preview={'before': {'bill_status': '已创建'}, 'after': {'bill_status': '已审核'},
                   'affected_rows': 1},
          preview_hash=hashlib.md5(req_no.encode()).hexdigest(),
          status=status, confirm_at=dt(ch['t'] + 24, 10),
          confirm_expire_at=dt(ch['t'] + 24, 10, 10),
          approved_at=dt(ch['t'] + 24, 10, 3),
          executed_at=dt(ch['t'] + 24, 10, 5) if lived else None,
          reversed_at=dt(ch['t'] + 25, 14) if status == 'reversed' else None,
          erp_bill_no=ch['so_no'] if lived else None,
          exec_result=({'code': 0, 'bill_no': ch['so_no'], 'message': '单据状态已更新'} if lived else
                       ({'code': 500, 'message': 'ERP单据被并行流程锁定'} if status == 'failed' else None)),
          fail_reason=('ERP单据被并行流程锁定，写入未生效' if status == 'failed' else
                       ('审批人驳回，未进入执行' if status == 'rejected' else None)),
          idem_key=idem, tx_id='TX2026%06d' % (500000 + i), retry_count=0,
          perm_snapshot={'role': ROLES[(i - 1) % 12][0], 'scope_dept_code': 'D%02d' % (2 + i % 5),
                         'scope_wh_code': 'W%02d' % (1 + i % 10), 'scope_emp_code': 'E%03d' % (2 + i % 6)},
          remark='用户在确认预览后提交'), C(ch['t'] + 24, 'D01', 'W01', 'E%03d' % i))
    S.add('sys_write_approval', dict(req_id=i, req_no=req_no, approver_id=1,
          approver_role='R01', approval_mode='self',
          result='rejected' if status == 'rejected' else 'approved',
          opinion='材料齐全，同意执行' if status != 'rejected' else '缺少变更依据，退回补充',
          approved_at=dt(ch['t'] + 24, 10, 3), erp_approval_ref=None,
          erp_callback_status=None, remark='一期自批留痕'),
          C(ch['t'] + 24, 'D01', 'W01', 'E001'))
    S.add('sys_idempotency_key', dict(idem_key=idem, req_id=i, user_id=i, tool_name=tool,
          payload_hash=hashlib.sha256(req_no.encode()).hexdigest(), result_ref=ch['so_no'],
          status='failed' if status == 'failed' else 'done', expire_at=dt(ch['t'] + 25, 10),
          remark='同一请求重复提交只生效一次'), C(ch['t'] + 24, 'D01', 'W01', 'E%03d' % i))
    S.add('sys_user_feedback', dict(message_id='MSG2026%06d' % (300000 + i), user_id=i,
          question=FEEDBACK_Q[(i - 1) % 12], answer_summary='已按单据状态与日期范围检索，返回%d条记录并附来源单据号。' % (3 + i % 9),
          is_correct=1 if i % 7 else 0, comment='结果与业务台账一致' if i % 7 else '希望补充按仓库维度汇总',
          handled=1 if i % 7 == 0 else 0, handle_remark='已纳入下月口径优化' if i % 7 == 0 else None,
          remark='会话结束后收集'), C(340 + i % 8, 'D01', 'W01', 'E%03d' % i))

REV_REQS = [3, 9, 15, 21, 27, 5, 11, 17, 23, 29]
for k, rid in enumerate(REV_REQS, 1):
    req = CHAIN[rid - 1]
    is_reverse = rid % 6 == 3
    S.add('sys_write_reversal', dict(req_id=rid, req_no=no('WR', rid),
          reversal_type='reverse' if is_reverse else 'cancel',
          reason=('客户取消该批次发货，需冲销已写入的单据状态' if is_reverse else
                  '执行未生效，用户撤回本次写操作申请'),
          operator_id=rid, original_snapshot={'bill_no': req['so_no'], 'bill_status': '已审核'},
          reverse_bill_no=no('CD', k) if is_reverse else None, reversal_status='success',
          reversed_at=dt(req['t'] + 26, 15),
          remark='冲销单据已生成' if is_reverse else '申请已撤回，无业务单据产生'),
          C(req['t'] + 26, 'D01', 'W01', 'E%03d' % rid))

for i, w in enumerate(SENSITIVE, 1):
    S.add('sys_sensitive_word', dict(word=w, category='自定义' if i % 3 else '违规',
          match_type='contains' if i % 4 else 'exact', action='refuse' if i % 3 else 'log',
          enabled=1, remark='闲聊拦截词库，命中后礼貌拒答'), C(-120 + i, 'D01', 'W01', 'E001'))

for i, (k, v, g, vt, desc) in enumerate(CFG, 1):
    S.add('sys_runtime_config', dict(cfg_key=k, cfg_value=v, cfg_group=g, value_type=vt,
          description=desc, is_secret=0, updated_by='E001', remark='运行时配置，变更需审计'),
          C(-100 + i, 'D01', 'W01', 'E001'))

S.dump('04_seed_system.sql')

print('\n--- ERP 各表行数 ---')
for t, c in sorted(E.count.items()):
    print('  %-28s %d' % (t, c))
print('--- 系统库各表行数 ---')
for t, c in sorted(S.count.items()):
    print('  %-28s %d' % (t, c))

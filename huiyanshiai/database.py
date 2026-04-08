import pymysql
from config import Config
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

class Database:
    def __init__(self):
        self.host = Config.MYSQL_HOST
        self.user = Config.MYSQL_USER
        self.password = Config.MYSQL_PASSWORD
        self.db = Config.MYSQL_DB
        
    def get_connection(self):
        return pymysql.connect(
            host=self.host,
            user=self.user,
            password=self.password,
            database=self.db,
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
    
    def init_db(self):
        """初始化数据库和表"""
        connection = pymysql.connect(
            host=self.host,
            user=self.user,
            password=self.password
        )
        
        try:
            with connection.cursor() as cursor:
                # 创建数据库
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS {self.db}")
                cursor.execute(f"USE {self.db}")
                
                # 创建用户表
                create_users_table_query = """
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(100) NOT NULL UNIQUE,
                    age INT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
                """
                cursor.execute(create_users_table_query)
                
                # 创建管理员表
                create_admins_table_query = """
                CREATE TABLE IF NOT EXISTS admins (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    email VARCHAR(100) NOT NULL UNIQUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP NULL
                )
                """
                cursor.execute(create_admins_table_query)
                
                # 创建数据分析表
                create_data_analysis_table_query = """
                CREATE TABLE IF NOT EXISTS health_data (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_name VARCHAR(100) NOT NULL,
                    age INT NOT NULL,
                    gender ENUM('男', '女', '其他') NOT NULL,
                    smoking_history VARCHAR(50),
                    bmi DECIMAL(5,2),
                    tumor_marker VARCHAR(50),
                    rna_marker VARCHAR(255),
                    gene_mutation VARCHAR(255),
                    family_history BOOLEAN DEFAULT FALSE,
                    alcohol_consumption ENUM('从不', '偶尔', '经常', '大量') DEFAULT '从不',
                    physical_activity ENUM('很少', '适度', '经常') DEFAULT '很少',
                    diet_habits TEXT,
                    symptoms TEXT,
                    risk_level ENUM('低', '中', '高') DEFAULT '低',
                    analysis_result TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_patient_name (patient_name),
                    INDEX idx_risk_level (risk_level)
                )
                """
                cursor.execute(create_data_analysis_table_query)
                
                # 1. 社区居民健康档案表
                create_residents_table = """
                CREATE TABLE IF NOT EXISTS residents (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    id_card VARCHAR(18) UNIQUE,           -- 身份证号（可选）
                    phone VARCHAR(20),
                    community VARCHAR(200),                -- 所属社区
                    address VARCHAR(500),
                    birth_date DATE,
                    gender ENUM('男', '女', '其他'),
                    family_history TEXT,                   -- 家族病史
                    smoking_history VARCHAR(50),           -- 吸烟史
                    alcohol_history VARCHAR(50),           -- 饮酒史
                    occupational_exposure TEXT,            -- 职业暴露
                    chronic_diseases TEXT,                 -- 慢性病史
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_community (community),
                    INDEX idx_phone (phone)
                )
                """
                cursor.execute(create_residents_table)

                # 2. RNA筛查记录表
                create_rna_screening_table = """
                CREATE TABLE IF NOT EXISTS rna_screening_records (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    resident_id INT NOT NULL,
                    sample_type ENUM('外周血', '尿液', '其他') DEFAULT '外周血',
                    sample_collected_at DATE,              -- 采样日期
                    lab_received_at DATETIME,              -- 实验室接收时间
                    rna_quality DECIMAL(5,2),              -- RNA完整性指标
                    test_method VARCHAR(100),              -- 检测方法（测序/qPCR等）
                    
                    -- 多癌种风险结果
                    lung_risk ENUM('低', '中', '高') DEFAULT '低',
                    colorectal_risk ENUM('低', '中', '高') DEFAULT '低',
                    breast_risk ENUM('低', '中', '高') DEFAULT '低',
                    liver_risk ENUM('低', '中', '高') DEFAULT '低',
                    gastric_risk ENUM('低', '中', '高') DEFAULT '低',
                    
                    -- 详细数据
                    biomarkers JSON,                       -- 标志物表达数据
                    risk_score DECIMAL(5,2),              -- 综合风险评分
                    report_pdf_path VARCHAR(500),         -- 报告PDF路径
                    recommendations TEXT,                 -- 个性化建议
                    
                    -- 状态字段
                    report_status ENUM('待检测', '检测中', '已完成', '已发放') DEFAULT '待检测',
                    is_high_risk BOOLEAN DEFAULT FALSE,
                    
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (resident_id) REFERENCES residents(id) ON DELETE CASCADE,
                    INDEX idx_resident (resident_id),
                    INDEX idx_risk (lung_risk, colorectal_risk, breast_risk)
                )
                """
                cursor.execute(create_rna_screening_table)

                # 3. 社区合作表
                create_communities_table = """
                CREATE TABLE IF NOT EXISTS communities (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(200) NOT NULL,            -- 社区/企业名称
                    type ENUM('社区', '企业', '医院', '体检中心') DEFAULT '社区',
                    contact_person VARCHAR(100),
                    contact_phone VARCHAR(20),
                    address VARCHAR(500),
                    contract_start DATE,
                    contract_end DATE,
                    service_fee DECIMAL(10,2),             -- 服务费标准
                    status ENUM('合作中', '已结束', '洽谈中') DEFAULT '洽谈中',
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
                cursor.execute(create_communities_table)

                # 4. 筛查活动表
                create_screening_events_table = """
                CREATE TABLE IF NOT EXISTS screening_events (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    community_id INT NOT NULL,
                    event_name VARCHAR(200),
                    event_date DATE,
                    location VARCHAR(500),
                    participant_count INT DEFAULT 0,
                    volunteer_count INT DEFAULT 0,          -- 志愿者人数
                    status ENUM('计划中', '进行中', '已完成', '已取消') DEFAULT '计划中',
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (community_id) REFERENCES communities(id),
                    INDEX idx_event_date (event_date)
                )
                """
                cursor.execute(create_screening_events_table)

                # 5. 随访记录表
                create_followup_records_table = """
                CREATE TABLE IF NOT EXISTS followup_records (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    resident_id INT NOT NULL,
                    screening_id INT NOT NULL,              -- 关联的筛查记录
                    followup_date DATE,
                    followup_type ENUM('电话', '微信', '上门', '门诊') DEFAULT '电话',
                    content TEXT,                           -- 随访内容
                    next_followup_date DATE,                -- 建议下次随访时间
                    status ENUM('待随访', '已完成', '失访') DEFAULT '待随访',
                    handler VARCHAR(100),                   -- 随访人员
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (resident_id) REFERENCES residents(id),
                    FOREIGN KEY (screening_id) REFERENCES rna_screening_records(id),
                    INDEX idx_next_date (next_followup_date),
                    INDEX idx_status (status)
                )
                """
                cursor.execute(create_followup_records_table)


                # 在 init_db 方法中添加
                # 创建癌症诊断记录表
                create_diagnosis_records_table = """
                CREATE TABLE IF NOT EXISTS cancer_diagnosis_records (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_name VARCHAR(100) NOT NULL,
                    image_path VARCHAR(500),
                    diagnosis_result VARCHAR(50) NOT NULL,
                    confidence DECIMAL(5,2) NOT NULL,
                    probabilities TEXT,
                    features TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_patient_name (patient_name),
                    INDEX idx_diagnosis_result (diagnosis_result),
                    INDEX idx_created_at (created_at)
                )
                """
                cursor.execute(create_diagnosis_records_table)


                # 1. 风险评估问卷表
                create_risk_assessment_table = """
                CREATE TABLE IF NOT EXISTS risk_assessments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT,
                    resident_id INT,
                    
                    -- 人口学信息
                    age INT NOT NULL,
                    gender ENUM('男', '女', '其他') NOT NULL,
                    occupation VARCHAR(100),
                    occupational_exposure TEXT COMMENT '职业暴露：石棉、苯、放射线等',
                    
                    -- 生活方式
                    smoking_status ENUM('从不', '已戒烟', '当前吸烟') DEFAULT '从不',
                    smoking_years INT DEFAULT 0,
                    smoking_per_day INT DEFAULT 0,
                    smoking_pack_years DECIMAL(5,2) DEFAULT 0,
                    alcohol_status ENUM('从不', '偶尔', '经常', '大量') DEFAULT '从不',
                    diet_red_meat ENUM('很少', '每周1-3次', '每周4-6次', '每天') DEFAULT '很少',
                    diet_vegetables ENUM('很少', '每天1-2份', '每天3份以上') DEFAULT '每天1-2份',
                    exercise_frequency ENUM('很少', '每周1-2次', '每周3-5次', '几乎每天') DEFAULT '很少',
                    
                    -- 家族史
                    family_cancer_history BOOLEAN DEFAULT FALSE,
                    family_cancer_details TEXT COMMENT '具体癌种和发病年龄',
                    
                    -- 个人病史
                    chronic_diseases TEXT COMMENT '慢性疾病：乙肝/丙肝、HPV感染、IBD等',
                    precancerous_history TEXT COMMENT '癌前病变史',
                    
                    -- 警示症状（近6个月）
                    symptom_weight_loss BOOLEAN DEFAULT FALSE COMMENT '不明原因体重下降',
                    symptom_cough BOOLEAN DEFAULT FALSE COMMENT '持续咳嗽/声音嘶哑>2周',
                    symptom_blood_stool BOOLEAN DEFAULT FALSE COMMENT '便血、黑便',
                    symptom_breast_lump BOOLEAN DEFAULT FALSE COMMENT '乳房肿块',
                    symptom_hematuria BOOLEAN DEFAULT FALSE COMMENT '血尿',
                    symptom_dysphagia BOOLEAN DEFAULT FALSE COMMENT '吞咽困难',
                    symptom_abdominal_pain BOOLEAN DEFAULT FALSE COMMENT '上腹痛',
                    symptom_other TEXT COMMENT '其他症状',
                    
                    -- 风险评分
                    risk_score INT DEFAULT 0,
                    risk_level ENUM('低', '中', '高') DEFAULT '低',
                    
                    -- 体格检查结果
                    physical_exam TEXT,
                    
                    -- 状态
                    status ENUM('待评估', '已评估', '已进入第二步', '已进入第三步') DEFAULT '待评估',
                    assessment_date DATE,
                    
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    
                    INDEX idx_user (user_id),
                    INDEX idx_risk_level (risk_level),
                    INDEX idx_status (status)
                )
                """
                cursor.execute(create_risk_assessment_table)

                # 2. 基础检查记录表
                create_basic_exam_table = """
                CREATE TABLE IF NOT EXISTS basic_examinations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    risk_assessment_id INT NOT NULL,
                    resident_id INT NOT NULL,
                    
                    -- 肺癌相关
                    chest_xray_result VARCHAR(50) COMMENT '正常/异常',
                    chest_ct_result VARCHAR(50) COMMENT '正常/结节/其他',
                    chest_ct_details TEXT COMMENT 'CT详细结果',
                    
                    -- 结直肠癌相关
                    fobt_result ENUM('阴性', '阳性', '未检测') DEFAULT '未检测',
                    fit_result ENUM('阴性', '阳性', '未检测') DEFAULT '未检测',
                    
                    -- 乳腺癌相关
                    breast_ultrasound_result VARCHAR(50) COMMENT '正常/结节/其他',
                    breast_birads VARCHAR(20) COMMENT 'BI-RADS分级',
                    mammogram_result VARCHAR(50) COMMENT '钼靶结果',
                    
                    -- 肝癌相关
                    liver_function TEXT COMMENT '肝功能结果',
                    afp_result VARCHAR(50) COMMENT 'AFP值',
                    liver_ultrasound_result VARCHAR(50) COMMENT '肝脏B超结果',
                    
                    -- 通用肿瘤标志物
                    cea_result VARCHAR(50) COMMENT 'CEA值',
                    ca19_9_result VARCHAR(50) COMMENT 'CA19-9值',
                    ca125_result VARCHAR(50) COMMENT 'CA125值',
                    
                    -- 综合判断
                    has_abnormality BOOLEAN DEFAULT FALSE,
                    abnormality_details TEXT,
                    
                    -- 结论
                    conclusion TEXT,
                    recommendation TEXT,
                    next_step ENUM('随访', '进入第三步', '定期复查', '专科就诊') DEFAULT '随访',
                    
                    exam_date DATE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    
                    FOREIGN KEY (risk_assessment_id) REFERENCES risk_assessments(id),
                    FOREIGN KEY (resident_id) REFERENCES residents(id),
                    INDEX idx_risk_assessment (risk_assessment_id)
                )
                """
                cursor.execute(create_basic_exam_table)

                # 3. RNA液体活检详细结果表
                create_rna_detailed_results_table = """
                CREATE TABLE IF NOT EXISTS rna_detailed_results (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    screening_record_id INT,  -- 关联到 rna_screening_records
                    resident_id INT NOT NULL,
                    
                    -- 各癌种风险概率
                    lung_risk_probability DECIMAL(5,2) COMMENT '肺癌风险概率%',
                    colorectal_risk_probability DECIMAL(5,2) COMMENT '结直肠癌风险概率%',
                    breast_risk_probability DECIMAL(5,2) COMMENT '乳腺癌风险概率%',
                    liver_risk_probability DECIMAL(5,2) COMMENT '肝癌风险概率%',
                    gastric_risk_probability DECIMAL(5,2) COMMENT '胃癌风险概率%',
                    esophageal_risk_probability DECIMAL(5,2) COMMENT '食管癌风险概率%',
                    
                    -- 检测质量指标
                    rna_quality_score DECIMAL(5,2) COMMENT 'RNA质量评分',
                    sequencing_depth INT COMMENT '测序深度',
                    detected_biomarkers TEXT COMMENT '检测到的标志物列表',
                    
                    -- 综合判断
                    overall_risk_level ENUM('低', '中', '高') DEFAULT '低',
                    need_clinical_intervention BOOLEAN DEFAULT FALSE,
                    
                    -- 下一步建议
                    next_action VARCHAR(200),
                    follow_up_months INT COMMENT '建议随访月数',
                    
                    -- 报告信息
                    report_generated_at DATETIME,
                    
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    
                    FOREIGN KEY (resident_id) REFERENCES residents(id),
                    INDEX idx_resident (resident_id)
                )
                """
                cursor.execute(create_rna_detailed_results_table)

                # 插入示例用户数据
                sample_users = [
                    ('张三', 'zhangsan@example.com', 25),
                    ('李四', 'lisi@example.com', 30),
                    ('王五', 'wangwu@example.com', 28)
                ]
                
                insert_user_query = "INSERT IGNORE INTO users (name, email, age) VALUES (%s, %s, %s)"
                for data in sample_users:
                    cursor.execute(insert_user_query, data)
                
                # 插入默认管理员账户
                default_admin_password = generate_password_hash('admin123')
                insert_admin_query = """
                INSERT IGNORE INTO admins (username, password_hash, email) 
                VALUES (%s, %s, %s)
                """
                admin_data = [
                    ('admin', default_admin_password, 'admin@example.com'),
                    ('superadmin', generate_password_hash('super123'), 'super@example.com')
                ]
                
                for admin in admin_data:
                    cursor.execute(insert_admin_query, admin)
                
                # 插入示例健康数据
                # insert_health_data_query = """
                # INSERT IGNORE INTO health_data 
                # (patient_name, age, gender, smoking_history, bmi, tumor_marker, 
                #  gene_mutation, family_history, alcohol_consumption, physical_activity,
                #  diet_habits, symptoms, risk_level, analysis_result)
                # VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                # """
                
                # sample_health_data = [
                #     ('张三', 45, '男', '20年吸烟史', 28.5, 'CEA: 5.2 ng/mL', 
                #      'EGFR L858R突变', True, '经常', '适度', 
                #      '高脂肪、低纤维', '咳嗽、胸痛', '高', 
                #      '高风险：建议进行CT检查和基因检测'),
                #     ('李四', 38, '女', '从未吸烟', 22.3, 'CA125: 35 U/mL', 
                #      'BRCA1突变', True, '偶尔', '经常', 
                #      '均衡饮食', '无明显症状', '中', 
                #      '中等风险：建议定期筛查'),
                #     ('王五', 52, '男', '已戒烟10年', 26.8, 'PSA: 3.8 ng/mL', 
                #      '未检测到突变', False, '大量', '很少', 
                #      '高盐饮食', '疲劳、体重下降', '中', 
                #      '中等风险：建议改善生活方式')
                # ]
                
                # for data in sample_health_data:
                #     cursor.execute(insert_health_data_query, data)
                
            connection.commit()
            print("数据库初始化成功！")
            print("数据分析表已创建")
            print("已添加示例健康数据")
        finally:
            connection.close()
    
    # ================ 用户管理方法 ================
    def get_all_users(self):
        """获取所有用户"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "SELECT * FROM users ORDER BY created_at DESC"
                cursor.execute(sql)
                result = cursor.fetchall()
                return result
        finally:
            connection.close()
    
    def get_user_by_id(self, user_id):
        """根据ID获取用户"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "SELECT * FROM users WHERE id = %s"
                cursor.execute(sql, (user_id,))
                result = cursor.fetchone()
                return result
        finally:
            connection.close()
    
    def add_user(self, name, email, age):
        """添加新用户"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "INSERT INTO users (name, email, age) VALUES (%s, %s, %s)"
                cursor.execute(sql, (name, email, age))
            connection.commit()
            return True
        except pymysql.err.IntegrityError:
            return False  # 邮箱重复
        finally:
            connection.close()
    
    def update_user(self, user_id, name, email, age):
        """更新用户信息"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "UPDATE users SET name = %s, email = %s, age = %s WHERE id = %s"
                cursor.execute(sql, (name, email, age, user_id))
            connection.commit()
            return cursor.rowcount > 0
        except pymysql.err.IntegrityError:
            return False  # 邮箱重复
        finally:
            connection.close()
    
    def delete_user(self, user_id):
        """删除用户"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "DELETE FROM users WHERE id = %s"
                cursor.execute(sql, (user_id,))
            connection.commit()
            return cursor.rowcount > 0
        finally:
            connection.close()
    
    # ================ 管理员方法 ================
    def get_admin_by_username(self, username):
        """根据用户名获取管理员"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "SELECT * FROM admins WHERE username = %s"
                cursor.execute(sql, (username,))
                result = cursor.fetchone()
                return result
        finally:
            connection.close()
    
    def verify_admin_password(self, username, password):
        """验证管理员密码"""
        admin = self.get_admin_by_username(username)
        if admin and check_password_hash(admin['password_hash'], password):
            # 更新最后登录时间
            self.update_admin_login_time(admin['id'])
            return admin
        return None
    
    def update_admin_login_time(self, admin_id):
        """更新管理员最后登录时间"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "UPDATE admins SET last_login = CURRENT_TIMESTAMP WHERE id = %s"
                cursor.execute(sql, (admin_id,))
            connection.commit()
        finally:
            connection.close()
    
    def create_admin(self, username, password, email):
        """创建新管理员账户"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                password_hash = generate_password_hash(password)
                sql = "INSERT INTO admins (username, password_hash, email) VALUES (%s, %s, %s)"
                cursor.execute(sql, (username, password_hash, email))
            connection.commit()
            return True
        except pymysql.err.IntegrityError:
            return False  # 用户名或邮箱重复
        finally:
            connection.close()
    
    def get_all_admins(self):
        """获取所有管理员"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "SELECT id, username, email, created_at, last_login FROM admins ORDER BY created_at DESC"
                cursor.execute(sql)
                result = cursor.fetchall()
                return result
        finally:
            connection.close()
    
    def add_health_data(self, data):
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = """
                INSERT INTO health_data 
                (patient_name, age, gender, smoking_history, bmi, tumor_marker, 
                rna_marker, gene_mutation, family_history, alcohol_consumption, 
                physical_activity, diet_habits, symptoms, risk_level, analysis_result)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (
                    data['patient_name'], data['age'], data['gender'], 
                    data['smoking_history'], data['bmi'], data['tumor_marker'],
                    data['rna_marker'], data['gene_mutation'], data['family_history'], 
                    data['alcohol_consumption'], data['physical_activity'],
                    data['diet_habits'], data['symptoms'], 
                    data['risk_level'], data['analysis_result']
                ))
            connection.commit()
            return cursor.lastrowid  # 返回插入记录的自增ID
        finally:
            connection.close()
    
    def get_all_health_data(self):
        """获取所有健康数据"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = """
                SELECT * FROM health_data 
                ORDER BY created_at DESC
                """
                cursor.execute(sql)
                result = cursor.fetchall()
                return result
        finally:
            connection.close()
    
    def get_health_data_by_id(self, data_id):
        """根据ID获取健康数据"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "SELECT * FROM health_data WHERE id = %s"
                cursor.execute(sql, (data_id,))
                result = cursor.fetchone()
                return result
        finally:
            connection.close()
    
    def get_health_statistics(self):
        """获取健康数据统计信息"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                # 统计总数
                sql_total = "SELECT COUNT(*) as total FROM health_data"
                cursor.execute(sql_total)
                total = cursor.fetchone()['total']
                
                # 按性别统计
                sql_gender = """
                SELECT gender, COUNT(*) as count 
                FROM health_data 
                GROUP BY gender
                """
                cursor.execute(sql_gender)
                gender_stats = cursor.fetchall()
                
                # 按风险等级统计
                sql_risk = """
                SELECT risk_level, COUNT(*) as count 
                FROM health_data 
                GROUP BY risk_level
                """
                cursor.execute(sql_risk)
                risk_stats = cursor.fetchall()
                
                # 平均年龄和BMI
                sql_avg = """
                SELECT 
                    AVG(age) as avg_age,
                    AVG(bmi) as avg_bmi
                FROM health_data
                """
                cursor.execute(sql_avg)
                avg_stats = cursor.fetchone()
                
                return {
                    'total': total,
                    'gender_stats': gender_stats,
                    'risk_stats': risk_stats,
                    'avg_stats': avg_stats
                }
        finally:
            connection.close()
    
    def delete_health_data(self, data_id):
        """删除健康数据"""
        connection = self.get_connection()
        try:
            with connection.cursor() as cursor:
                sql = "DELETE FROM health_data WHERE id = %s"
                cursor.execute(sql, (data_id,))
            connection.commit()
            return cursor.rowcount > 0
        finally:
            connection.close()
    
    def analyze_health_data(self, data):
        """分析健康数据并返回风险评估"""
        risk_level = '低'
        analysis_result = []
        
        # BMI分析
        if data.get('bmi'):
            try:
                bmi = float(data['bmi'])
                if bmi < 18.5:
                    analysis_result.append("体重过轻")
                elif 18.5 <= bmi < 24:
                    analysis_result.append("体重正常")
                elif 24 <= bmi < 28:
                    analysis_result.append("超重")
                    risk_level = '中' if risk_level == '低' else risk_level
                elif bmi >= 28:
                    analysis_result.append("肥胖")
                    risk_level = '高'
            except ValueError:
                pass
        
        # 吸烟史分析
        if data.get('smoking_history'):
            smoking_history = str(data['smoking_history']).lower()
            if '吸烟' in smoking_history or 'smok' in smoking_history:
                analysis_result.append("吸烟增加患病风险")
                risk_level = '中' if risk_level == '低' else '高' if risk_level == '中' else '高'
        
        # 年龄分析
        age = data.get('age')
        if age:
            try:
                age_int = int(age)
                if age_int > 50:
                    analysis_result.append("年龄超过50岁，建议定期筛查")
                    risk_level = '中' if risk_level == '低' else risk_level
                elif age_int > 40:
                    analysis_result.append("年龄超过40岁，建议关注健康")
            except ValueError:
                pass
        
        # 家族病史分析
        if data.get('family_history'):
            analysis_result.append("有家族病史，需要密切关注")
            risk_level = '中' if risk_level == '低' else '高' if risk_level == '中' else '高'
        
        # 饮酒情况分析
        if data.get('alcohol_consumption') in ['经常', '大量']:
            analysis_result.append("饮酒过量，建议控制")
            risk_level = '中' if risk_level == '低' else risk_level
        
        # 体力活动分析
        if data.get('physical_activity') == '很少':
            analysis_result.append("缺乏运动，建议增加体力活动")
        
        # 生成最终分析报告
        if not analysis_result:
            analysis_result.append("健康状况良好，继续保持健康生活方式")
        else:
            # 添加建议
            if risk_level == '高':
                analysis_result.append("建议：立即就医咨询，进行详细检查")
            elif risk_level == '中':
                analysis_result.append("建议：定期体检，改善生活习惯")
            else:
                analysis_result.append("建议：继续保持健康生活方式，每年体检一次")
        
        result_text = "健康风险评估：\n" + "\n".join([f"- {item}" for item in analysis_result])
        
        return {
            'risk_level': risk_level,
            'analysis_result': result_text
        }
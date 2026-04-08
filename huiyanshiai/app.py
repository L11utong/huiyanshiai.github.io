from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from config import Config
from database import Database
from functools import wraps
from datetime import datetime
from cancer_diagnosis_simple import diagnosis_model, allowed_file, save_uploaded_file
import os
import time

# 创建Flask应用
app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = 'your-secret-key-change-this-in-production'


# 配置上传文件夹
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# 初始化数据库
db = Database()

# 管理员登录装饰器
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            flash('请先登录管理员账户！', 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    """首页"""
    return render_template('index.html')

# ================ 用户管理路由 ================
@app.route('/users')
def user_management():
    """用户管理页面"""
    users = db.get_all_users()
    
    # 计算统计数据
    user_count = len(users)
    
    # 计算7日内新增用户（这里简化为总用户数，实际应该基于创建时间）
    recent_users = min(3, user_count)  # 示例数据
    
    # 计算平均年龄
    ages = [user['age'] for user in users if user['age']]
    avg_age = sum(ages) / len(ages) if ages else 0
    
    # 活跃用户比例（示例数据）
    activity_rate = 85  # 示例数据
    
    return render_template('users.html', 
                        users=users,
                         user_count=user_count,
                         recent_users=recent_users,
                         avg_age=round(avg_age, 1),
                         activity_rate=activity_rate)

@app.route('/add_user', methods=['GET', 'POST'])
def add_user():
    """添加用户页面"""
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        age = request.form.get('age')
        
        # 验证必填字段
        if not name or not email:
            flash('姓名和邮箱为必填项！', 'error')
            return render_template('add_user.html')
        
        # 处理年龄字段
        try:
            age_int = int(age) if age else None
        except ValueError:
            flash('年龄必须是数字！', 'error')
            return render_template('add_user.html')
        
        # 添加用户到数据库
        if db.add_user(name, email, age_int):
            flash('用户添加成功！', 'success')
            return redirect(url_for('user_management'))
        else:
            flash('邮箱已存在！', 'error')
            return render_template('add_user.html')
    
    return render_template('add_user.html')

@app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
def edit_user(user_id):
    """编辑用户页面"""
    user = db.get_user_by_id(user_id)
    if not user:
        flash('用户不存在！', 'error')
        return redirect(url_for('user_management'))
    
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        age = request.form.get('age')
        
        # 验证必填字段
        if not name or not email:
            flash('姓名和邮箱为必填项！', 'error')
            return render_template('edit_user.html', user=user)
        
        # 处理年龄字段
        try:
            age_int = int(age) if age else None
        except ValueError:
            flash('年龄必须是数字！', 'error')
            return render_template('edit_user.html', user=user)
        
        # 更新用户信息
        if db.update_user(user_id, name, email, age_int):
            flash('用户信息更新成功！', 'success')
            return redirect(url_for('user_management'))
        else:
            flash('邮箱已存在或更新失败！', 'error')
            return render_template('edit_user.html', user=user)
    
    return render_template('edit_user.html', user=user)

@app.route('/delete_user/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    """删除用户（AJAX接口）"""
    try:
        if db.delete_user(user_id):
            return jsonify({'success': True, 'message': '用户删除成功'})
        else:
            return jsonify({'success': False, 'error': '用户不存在'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ================ 管理员路由 ================
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """管理员登录页面"""
    # 如果已登录，直接跳转到后台
    if session.get('is_admin'):
        return redirect(url_for('admin_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember')
        
        if not username or not password:
            flash('请输入管理员账号和密码！', 'error')
            return render_template('login.html')
        
        # 验证管理员凭据
        admin = db.verify_admin_password(username, password)
        
        if admin:
            # 设置session
            session['is_admin'] = True
            session['username'] = username
            session['email'] = admin['email']
            session['admin_id'] = admin['id']
            
            # 如果勾选"记住我"，设置更长的session有效期
            if remember:
                session.permanent = True
            else:
                session.permanent = False
            
            flash('登录成功！', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('管理员账号或密码错误！', 'error')
            return render_template('login.html')
    
    return render_template('login.html')

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """管理员后台"""
    # 获取统计信息
    user_count = len(db.get_all_users())
    admin_count = len(db.get_all_admins())
    admins = db.get_all_admins()
    
    # 获取当前管理员信息
    current_admin = db.get_admin_by_username(session['username'])
    last_login = current_admin['last_login'].strftime('%Y-%m-%d %H:%M:%S') if current_admin['last_login'] else '从未登录'
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    return render_template('admin_dashboard.html', 
                         user_count=user_count,
                         admin_count=admin_count,
                         admins=admins,
                         last_login=last_login,
                         current_time=current_time)

@app.route('/admin/logout')
@admin_required
def admin_logout():
    """管理员退出登录"""
    session.clear()
    flash('您已成功退出登录！', 'success')
    return redirect(url_for('index'))

# 在 app.py 中添加/修改以下路由

# ================ 数据分析路由（用户端 - 仅表单提交） ================
@app.route('/data_analysis')
def data_analysis():
    """数据分析页面（用户端 - 仅显示表单）"""
    return render_template('data_analysis.html')

# 用户端 - 提交数据（POST请求）
@app.route('/submit_health_data', methods=['POST'])
def submit_health_data():
    """提交健康数据并跳转到报告页面"""
    try:
        # 获取表单数据
        patient_name = request.form.get('patient_name')
        age = request.form.get('age')
        gender = request.form.get('gender')
        smoking_history = request.form.get('smoking_history')
        bmi = request.form.get('bmi')
        tumor_marker = request.form.get('tumor_marker')
        rna_marker = request.form.get('rna_marker')
        gene_mutation = request.form.get('gene_mutation')
        family_history = request.form.get('family_history') == 'true'
        alcohol_consumption = request.form.get('alcohol_consumption')
        physical_activity = request.form.get('physical_activity')
        diet_habits = request.form.get('diet_habits')
        symptoms = request.form.get('symptoms')
        risk_level = request.form.get('risk_level')
        
        # 验证必填字段
        if not patient_name or not age or not gender:
            flash('姓名、年龄和性别为必填项！', 'error')
            return redirect(url_for('data_analysis'))
        
        # 准备数据
        health_data = {
            'patient_name': patient_name,
            'age': int(age),
            'gender': gender,
            'smoking_history': smoking_history,
            'bmi': float(bmi) if bmi else None,
            'tumor_marker': tumor_marker,
            'rna_marker': rna_marker,
            'gene_mutation': gene_mutation,
            'family_history': family_history,
            'alcohol_consumption': alcohol_consumption,
            'physical_activity': physical_activity,
            'diet_habits': diet_habits,
            'symptoms': symptoms,
            'risk_level': risk_level
        }
        
        # 分析数据
        analysis_result = db.analyze_health_data(health_data)
        health_data.update(analysis_result)
        
        # 保存到数据库
        record_id = db.add_health_data(health_data)
        
        # 关键：跳转到报告页面
        return redirect(url_for('rna_report', record_id=record_id))
        
    except ValueError as e:
        flash(f'数据格式错误：{str(e)}', 'error')
        return redirect(url_for('data_analysis'))
    except Exception as e:
        flash(f'提交失败：{str(e)}', 'error')
        return redirect(url_for('data_analysis'))


# 报告页面路由
@app.route('/rna_report/<int:record_id>')
def rna_report(record_id):
    """RNA健康报告页面"""
    try:
        # 获取健康数据
        health_data = db.get_health_data_by_id(record_id)
        if not health_data:
            flash('数据不存在！', 'error')
            return redirect(url_for('data_analysis'))
        
        # 计算健康评分
        health_score = calculate_health_score(health_data)
        
        # 获取推荐检查项目
        recommended_tests = get_recommended_tests(health_data)
        
        # 获取RNA标志物解读
        rna_interpretation = get_rna_interpretation(health_data.get('rna_marker', ''))
        
        return render_template('rna_report.html', 
                             data=health_data,
                             health_score=health_score,
                             recommended_tests=recommended_tests,
                             rna_interpretation=rna_interpretation,
                             report_date=datetime.now())
    except Exception as e:
        flash(f'加载报告失败：{str(e)}', 'error')
        return redirect(url_for('data_analysis'))

def calculate_health_score(health_data):
    """计算健康评分"""
    score = 80  # 基础分
    risk_factors = []
    
    # BMI 影响
    bmi = health_data.get('bmi')
    if bmi:
        if bmi < 18.5 or bmi > 28:
            score -= 10
            risk_factors.append('BMI异常')
        elif bmi > 24:
            score -= 5
            risk_factors.append('体重超标')
    
    # 吸烟史影响
    smoking = health_data.get('smoking_history', '')
    if smoking and ('吸烟' in smoking or 'smok' in smoking.lower()):
        score -= 15
        risk_factors.append('吸烟史')
    
    # 年龄影响
    age = health_data.get('age', 0)
    if age > 60:
        score -= 10
        risk_factors.append('年龄超过60岁')
    elif age > 50:
        score -= 5
        risk_factors.append('年龄超过50岁')
    
    # 家族病史
    if health_data.get('family_history'):
        score -= 15
        risk_factors.append('有癌症家族史')
    
    # 饮酒影响
    alcohol = health_data.get('alcohol_consumption', '')
    if alcohol in ['经常', '大量']:
        score -= 10
        risk_factors.append('饮酒过量')
    
    # RNA标志物分析
    rna_marker = health_data.get('rna_marker', '')
    if rna_marker:
        if '高表达' in rna_marker or '上调' in rna_marker:
            score -= 20
            risk_factors.append('RNA标志物高表达')
        elif '阳性' in rna_marker:
            score -= 15
            risk_factors.append('RNA标志物阳性')
    
    # 肿瘤标志物分析
    tumor_marker = health_data.get('tumor_marker', '')
    if tumor_marker and any(x in tumor_marker.upper() for x in ['CEA', 'CA19-9', 'CA125', 'PSA']):
        score -= 15
        risk_factors.append('肿瘤标志物异常')
    
    # 风险等级修正
    risk_level = health_data.get('risk_level', '低')
    if risk_level == '高':
        score = min(score, 50)
    elif risk_level == '中':
        score = min(score, 70)
    
    # 确定等级文字
    if score >= 80:
        level = '优秀'
        level_desc = '健康状况良好，请继续保持'
    elif score >= 60:
        level = '良好'
        level_desc = '健康状况较好，注意保持'
    elif score >= 40:
        level = '需关注'
        level_desc = '存在一些风险因素，建议改善生活习惯'
    else:
        level = '高风险'
        level_desc = '存在较多风险因素，建议尽快就医检查'
    
    return {
        'score': max(0, min(100, score)),
        'level': level,
        'level_desc': level_desc,
        'risk_factors': risk_factors
    }

def get_recommended_tests(health_data):
    """获取推荐检查项目"""
    tests = []
    age = health_data.get('age', 0)
    gender = health_data.get('gender', '')
    risk_level = health_data.get('risk_level', '低')
    rna_marker = health_data.get('rna_marker', '')
    
    # 基础检查
    tests.append({'name': '血常规检查', 'priority': 'medium', 'reason': '基础健康评估'})
    tests.append({'name': '肝功能检查', 'priority': 'medium', 'reason': '评估肝脏健康状况'})
    
    # 年龄相关推荐
    if age >= 40:
        tests.append({'name': '低剂量螺旋CT', 'priority': 'high', 'reason': '肺癌早期筛查'})
        tests.append({'name': '胃肠镜检查', 'priority': 'medium', 'reason': '消化道肿瘤筛查'})
    
    if age >= 35 and gender == '女':
        tests.append({'name': '乳腺超声+钼靶', 'priority': 'high', 'reason': '乳腺癌筛查'})
        tests.append({'name': '宫颈TCT+HPV', 'priority': 'medium', 'reason': '宫颈癌筛查'})
    
    if age >= 40 and gender == '男':
        tests.append({'name': '前列腺特异性抗原(PSA)', 'priority': 'medium', 'reason': '前列腺癌筛查'})
    
    # 风险等级相关推荐
    if risk_level == '高':
        tests.append({'name': 'PET-CT全身扫描', 'priority': 'urgent', 'reason': '高风险人群深度筛查'})
        tests.append({'name': '肿瘤标志物全套', 'priority': 'high', 'reason': '全面评估肿瘤风险'})
    
    # RNA标志物相关推荐
    if rna_marker:
        tests.append({'name': '循环肿瘤DNA检测', 'priority': 'high', 'reason': '基于RNA标志物结果'})
    
    return tests

def get_rna_interpretation(rna_marker):
    """获取RNA标志物解读"""
    if not rna_marker:
        return {
            'has_data': False,
            'summary': '未检测RNA标志物',
            'details': 'RNA标志物检测可提供更早期的癌症风险评估，建议下次检测时添加。',
            'recommendation': '建议进行RNA液体活检补充检测'
        }
    
    if '高表达' in rna_marker or '上调' in rna_marker:
        return {
            'has_data': True,
            'summary': 'RNA标志物表达水平显著升高',
            'details': '检测到循环RNA标志物表达水平显著升高，这可能提示存在早期肿瘤信号或炎症反应。建议结合其他临床指标综合评估。',
            'recommendation': '建议进行影像学检查进一步确认，同时3-6个月后复查RNA标志物'
        }
    elif '阳性' in rna_marker:
        return {
            'has_data': True,
            'summary': 'RNA标志物阳性',
            'details': '检测到RNA标志物阳性，提示可能存在潜在风险。建议定期监测，关注身体变化。',
            'recommendation': '建议6个月后复查，同时关注相关癌症的早期症状'
        }
    else:
        return {
            'has_data': True,
            'summary': 'RNA标志物在正常范围内',
            'details': f'检测到{rna_marker}，表达水平在参考范围内，未发现明显异常。',
            'recommendation': '建议保持健康生活方式，每年定期体检'
        }


# ================ 风险初筛路由 ================
@app.route('/risk_screening')
def risk_screening():
    """风险初筛页面"""
    return render_template('risk_screening.html')

@app.route('/api/risk_assessment', methods=['POST'])
def api_risk_assessment():
    """提交风险评估问卷API"""
    try:
        data = request.get_json()
        
        # 计算风险评分
        score = 0
        age = data.get('age', 0)
        if age >= 50:
            score += 2
        elif age >= 40:
            score += 1
        
        if data.get('family_cancer'):
            score += 2
        
        smoking_years = data.get('smoking_years', 0)
        smoking_per_day = data.get('smoking_per_day', 0)
        if smoking_years and smoking_per_day:
            pack_years = (smoking_years * smoking_per_day) / 20
            if pack_years >= 20:
                score += 2
        
        chronic_diseases = data.get('chronic_diseases', '')
        if '乙肝' in chronic_diseases or 'HPV' in chronic_diseases or '炎症性肠病' in chronic_diseases:
            score += 2
        
        symptom_count = len(data.get('symptoms', []))
        if symptom_count >= 1:
            score += 3
        
        risk_level = '高' if score >= 4 else '低'
        
        # 保存到数据库
        assessment_id = db.save_risk_assessment(data, score, risk_level)
        
        return jsonify({
            'success': True,
            'score': score,
            'risk_level': risk_level,
            'assessment_id': assessment_id,
            'next_step': '基础医学检查' if score >= 4 else '定期随访'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ================ 基础医学检查路由 ================
@app.route('/basic_examination')

def basic_examination():
    """基础医学检查页面"""
    return render_template('basic_examination.html')

@app.route('/api/basic_examination', methods=['POST'])
def api_basic_examination():
    """保存基础检查结果API"""
    try:
        data = request.get_json()
        record_id = db.save_basic_examination(data)
        return jsonify({'success': True, 'record_id': record_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
    
@app.route('/rna_diagnosis')
def rna_diagnosis():
    """RNA液体活检诊断页面"""
    return render_template('rna_diagnosis.html')    

# ================ RNA液体活检详细报告 ================
@app.route('/rna_detailed_report/<int:record_id>')
def rna_detailed_report(record_id):
    """RNA液体活检详细报告页面"""
    try:
        result = db.get_rna_detailed_result(record_id)
        return render_template('rna_detailed_report.html', data=result)
    except Exception as e:
        flash(f'加载报告失败：{str(e)}', 'error')
        return redirect(url_for('rna_screening'))



# ================ 管理员后台 - 数据统计与分析 ================
@app.route('/admin/data_statistics')
@admin_required
def admin_data_statistics():
    """管理员后台 - 数据统计与分析页面"""
    try:
        # 获取健康数据统计
        stats = db.get_health_statistics()
        
        # 获取所有健康数据
        all_data = db.get_all_health_data()
        
        # 获取最近10条数据用于展示
        recent_data = all_data[:10] if len(all_data) > 10 else all_data
        
        # 获取额外统计信息
        total_patients = len(all_data)
        
        # RNA标志物统计（新增）
        rna_positive_count = sum(1 for d in all_data if d.get('rna_marker'))
        
        # 各风险等级人数
        risk_counts = {'低': 0, '中': 0, '高': 0}
        for d in all_data:
            risk = d.get('risk_level', '低')
            if risk in risk_counts:
                risk_counts[risk] += 1
        
        return render_template('admin_data_statistics.html', 
                             stats=stats,
                             health_data=all_data,
                             recent_data=recent_data,
                             total_patients=total_patients,
                             rna_positive_count=rna_positive_count,
                             risk_counts=risk_counts)
    except Exception as e:
        flash(f'加载数据失败：{str(e)}', 'error')
        return render_template('admin_data_statistics.html', 
                             stats={'total': 0, 'gender_stats': [], 'risk_stats': [], 'avg_stats': {'avg_age': 0, 'avg_bmi': 0}},
                             health_data=[],
                             recent_data=[])


# ================ 系统信息 ================
@app.route('/system/info')
@admin_required
def system_info():
    """系统信息API"""
    user_count = len(db.get_all_users())
    admin_count = len(db.get_all_admins())
    
    return jsonify({
        'user_count': user_count,
        'admin_count': admin_count,
        'database': 'MySQL',
        'uptime': f'{int(time.time() - app_start_time)}秒',
        'admin': session['username']
    })

@app.route('/admin/add', methods=['POST'])
@admin_required
def add_admin():
    """添加管理员API"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        email = data.get('email')
        
        if not username or not password or not email:
            return jsonify({'success': False, 'error': '请填写完整信息'})
        
        if db.create_admin(username, password, email):
            return jsonify({'success': True, 'message': '管理员添加成功'})
        else:
            return jsonify({'success': False, 'error': '用户名或邮箱已存在'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/delete_admin/<int:admin_id>', methods=['DELETE'])
@admin_required
def delete_admin(admin_id):
    """删除管理员"""
    try:
        # 不能删除自己
        if admin_id == session.get('admin_id'):
            return jsonify({'success': False, 'error': '不能删除当前登录的管理员'})
        
        connection = db.get_connection()
        with connection.cursor() as cursor:
            sql = "DELETE FROM admins WHERE id = %s"
            cursor.execute(sql, (admin_id,))
        connection.commit()
        connection.close()
        
        if cursor.rowcount > 0:
            return jsonify({'success': True, 'message': '管理员删除成功'})
        else:
            return jsonify({'success': False, 'error': '管理员不存在'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
    

@app.errorhandler(404)
def page_not_found(error):
    """404错误处理"""
    if request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html:
        # 如果客户端接受JSON，返回JSON响应
        response = jsonify({'error': 'Not found', 'message': '请求的资源不存在'})
        response.status_code = 404
        return response
    # 否则返回HTML页面
    return render_template('errors/404.html'), 404


# 添加自定义Jinja过滤器
@app.template_filter('average')
def average_filter(values):
    if not values:
        return 0
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else 0

@app.template_filter('select')
def select_filter(value):
    return value


# ================ 癌症诊断路由 ================


@app.route('/cancer_diagnosis/history')
@admin_required
def cancer_diagnosis_history():
    """诊断历史记录"""
    try:
        conn = db.get_connection()
        with conn.cursor() as cursor:
            sql = """
                SELECT * FROM cancer_diagnosis_records 
                ORDER BY created_at DESC 
                LIMIT 100
            """
            cursor.execute(sql)
            records = cursor.fetchall()
        conn.close()
        
        return render_template('diagnosis_history.html', records=records)
    except Exception as e:
        flash(f'获取历史记录失败: {str(e)}', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/api/cancer_diagnosis/statistics')
def cancer_diagnosis_statistics():
    """诊断统计API"""
    try:
        conn = db.get_connection()
        with conn.cursor() as cursor:
            # 总数统计
            cursor.execute("SELECT COUNT(*) as total FROM cancer_diagnosis_records")
            total = cursor.fetchone()['total']
            
            # 按结果分类统计
            cursor.execute("""
                SELECT diagnosis_result, COUNT(*) as count 
                FROM cancer_diagnosis_records 
                GROUP BY diagnosis_result
            """)
            result_stats = cursor.fetchall()
            
            # 置信度分布
            cursor.execute("""
                SELECT 
                    CASE 
                        WHEN confidence >= 90 THEN '高置信度(≥90%)'
                        WHEN confidence >= 70 THEN '中置信度(70-89%)'
                        WHEN confidence >= 50 THEN '低置信度(50-69%)'
                        ELSE '极低置信度(<50%)'
                    END as confidence_level,
                    COUNT(*) as count
                FROM cancer_diagnosis_records 
                GROUP BY confidence_level
            """)
            confidence_stats = cursor.fetchall()
            
        conn.close()
        
        return jsonify({
            'total': total,
            'result_stats': result_stats,
            'confidence_stats': confidence_stats
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    

# ================ RNA液体活检筛查路由 ================

@app.route('/rna_screening')
def rna_screening():
    """RNA筛查主页面"""
    return render_template('rna_screening.html')

@app.route('/rna_screening/upload', methods=['POST'])
def rna_screening_upload():
    """上传RNA检测数据（用于B端批量导入或C端录入）"""
    try:
        data = request.get_json()
        # 处理RNA数据入库逻辑
        # ...
        return jsonify({'success': True, 'message': '数据已提交'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/rna_screening/report/<int:record_id>')
def rna_screening_report(record_id):
    """生成RNA筛查报告页面"""
    # 从数据库获取记录，生成可视化报告
    return render_template('rna_report.html', record_id=record_id)

# ================ 社区健康管理路由 ================

@app.route('/community/dashboard')
@admin_required
def community_dashboard():
    """社区管理后台"""
    # 统计各社区筛查数据、高风险人群等
    return render_template('community_dashboard.html')

@app.route('/community/residents')
@admin_required
def community_residents():
    """居民健康档案管理"""
    residents = db.get_all_residents()
    return render_template('residents.html', residents=residents)

@app.route('/community/events')
@admin_required
def community_events():
    """筛查活动管理"""
    events = db.get_all_events()
    return render_template('screening_events.html', events=events)

@app.route('/api/community/statistics')
def community_statistics():
    """社区健康数据统计API"""
    stats = {
        'total_residents': db.count_residents(),
        'high_risk_count': db.count_high_risk_residents(),
        'screening_completed': db.count_completed_screenings(),
        'communities_count': db.count_communities()
    }
    return jsonify(stats)



# 在 app.py 中添加

@app.route('/submit_health_data_api', methods=['POST'])
def submit_health_data_api():
    """提交健康数据API（返回JSON）"""
    try:
        data = request.get_json()
        
        # 验证必填字段
        if not data.get('patient_name') or not data.get('age') or not data.get('gender'):
            return jsonify({'success': False, 'error': '姓名、年龄和性别为必填项！'})
        
        # 分析数据
        analysis_result = db.analyze_health_data(data)
        data.update(analysis_result)
        
        # 保存到数据库
        record_id = db.add_health_data(data)
        
        return jsonify({
            'success': True,
            'record_id': record_id,
            'message': '数据提交成功'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500




# 添加路由（确保在文件末尾，其他路由之后）
@app.route('/cancer_diagnosis')
def cancer_diagnosis():
    """癌症诊断页面"""
    return render_template('cancer_diagnosis.html')

@app.route('/cancer_diagnosis/predict', methods=['POST'])
def cancer_diagnosis_predict():
    """癌症诊断预测接口"""
    try:
        # 检查是否有文件上传
        if 'image' not in request.files:
            return jsonify({'success': False, 'error': '请选择要上传的图片'})
        
        file = request.files['image']
        
        if file.filename == '':
            return jsonify({'success': False, 'error': '请选择要上传的图片'})
        
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'error': '不支持的文件格式，请上传图片文件（png, jpg, jpeg, bmp）'})
        
        # 保存文件
        filepath, filename = save_uploaded_file(file, app.config['UPLOAD_FOLDER'])
        
        try:
            # 进行预测
            result = diagnosis_model.predict(filepath)
            
            # 添加文件路径
            result['image_path'] = url_for('static', filename=f'uploads/{filename}')
            result['filename'] = filename
            
            return jsonify(result)
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return jsonify({'success': False, 'error': f'分析失败: {str(e)}'})
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'服务器错误: {str(e)}'}), 500


@app.route('/product_services')
def product_services():
    """产品服务页面"""
    return render_template('product_services.html')

@app.route('/partners')
def partners():
    """合作伙伴页面"""
    return render_template('partners.html')


if __name__ == '__main__':
    # 记录应用启动时间
    app_start_time = time.time()
    
    # 初始化数据库
    print("正在初始化数据库...")
    db.init_db()
    
    # 运行应用
    print("\n=== Flask 应用启动信息 ===")
    print("应用启动中...")
    print("首页地址：http://127.0.0.1:5009")
    # print("数据分析：http://127.0.0.1:5009/data_analysis")
    print("管理员登录：http://127.0.0.1:5009/admin/login")
    print("\n默认管理员账户：")
    # print("  用户名: admin, 密码: admin123")
    # print("  用户名: superadmin, 密码: super123")
    print("=" * 30)
    
    app.run(debug=True, host='0.0.0.0', port=5009)

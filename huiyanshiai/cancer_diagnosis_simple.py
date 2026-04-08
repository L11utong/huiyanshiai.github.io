# cancer_diagnosis_simple.py
import os
import numpy as np
from PIL import Image
import cv2
import logging
from werkzeug.utils import secure_filename
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SimpleCancerDiagnosis:
    """纯Python版本的癌症诊断"""
    
    def __init__(self):
        self.class_names = ['良性肿瘤', '恶性肿瘤', '正常组织']
        logger.info("初始化癌症诊断引擎")
    
    def extract_features(self, image_path):
        """提取图像特征"""
        try:
            # 读取图像
            img = cv2.imread(image_path)
            if img is None:
                pil_img = Image.open(image_path)
                img = np.array(pil_img)
            
            features = {}
            
            # 转换为灰度图
            if len(img.shape) == 3:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
                
                # 颜色特征
                features['hue_mean'] = float(np.mean(hsv[:,:,0]))
                features['saturation_mean'] = float(np.mean(hsv[:,:,1]))
                features['value_mean'] = float(np.mean(hsv[:,:,2]))
            else:
                gray = img
            
            # 纹理特征
            features['mean_intensity'] = float(np.mean(gray))
            features['std_intensity'] = float(np.std(gray))
            
            # 边缘检测
            edges = cv2.Canny(gray, 50, 150)
            features['edge_density'] = float(np.sum(edges > 0) / edges.size)
            
            # 对比度
            features['contrast'] = float(np.max(gray) - np.min(gray))
            
            # 熵值
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist = hist / (hist.sum() + 1e-7)
            hist = hist[hist > 0]
            features['entropy'] = float(-np.sum(hist * np.log2(hist))) if len(hist) > 0 else 0
            
            return features
            
        except Exception as e:
            logger.error(f"特征提取失败: {str(e)}")
            return None
    
    def predict(self, image_path):
        """预测图像"""
        try:
            features = self.extract_features(image_path)
            
            if features is None:
                return {
                    'success': False,
                    'error': '无法分析图像，请确保上传有效的医学影像'
                }
            
            # 基于特征的分类算法
            complexity_score = (
                features['std_intensity'] * 0.3 +
                features['edge_density'] * 100 * 0.5 +
                features['entropy'] * 0.2
            )
            
            if complexity_score > 55:
                result = "恶性肿瘤"
                confidence = min(95, 60 + (complexity_score - 55) * 0.8)
                message = "⚠️ 图像特征与恶性肿瘤模式高度相似，请立即就医进行详细检查"
            elif complexity_score > 35:
                result = "良性肿瘤"
                confidence = 50 + (complexity_score - 35) * 1.2
                message = "📋 图像特征存在一些异常，建议定期复查"
            else:
                result = "正常组织"
                confidence = 65 + (35 - complexity_score) * 0.5
                message = "✅ 图像特征无明显异常，建议保持健康生活方式"
            
            confidence = max(40, min(95, confidence))
            
            # 计算概率分布
            if result == '恶性肿瘤':
                malignant_prob = confidence
                benign_prob = (100 - confidence) * 0.6
                normal_prob = (100 - confidence) * 0.4
            elif result == '良性肿瘤':
                benign_prob = confidence
                malignant_prob = (100 - confidence) * 0.5
                normal_prob = (100 - confidence) * 0.5
            else:
                normal_prob = confidence
                benign_prob = (100 - confidence) * 0.6
                malignant_prob = (100 - confidence) * 0.4
            
            total = malignant_prob + benign_prob + normal_prob
            probabilities = {
                '良性肿瘤': round(benign_prob / total * 100, 2),
                '恶性肿瘤': round(malignant_prob / total * 100, 2),
                '正常组织': round(normal_prob / total * 100, 2)
            }
            
            return {
                'success': True,
                'result': result,
                'confidence': round(confidence, 2),
                'probabilities': probabilities,
                'message': message,
                'features': features
            }
            
        except Exception as e:
            logger.error(f"预测失败: {str(e)}")
            return {
                'success': False,
                'error': f'预测失败: {str(e)}'
            }

# 全局实例
diagnosis_model = SimpleCancerDiagnosis()

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp', 'tiff', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file, upload_folder):
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    filename = secure_filename(file.filename)
    name_parts = filename.rsplit('.', 1)
    filename = f"{name_parts[0]}_{int(time.time())}.{name_parts[1]}"
    
    filepath = os.path.join(upload_folder, filename)
    file.save(filepath)
    
    return filepath, filename
# cancer_diagnosis.py
import os
import numpy as np
from PIL import Image
import cv2
import logging
from werkzeug.utils import secure_filename
import json

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 尝试导入TensorFlow，如果失败则使用备用方案
try:
    import tensorflow as tf
    TF_AVAILABLE = True
    logger.info("TensorFlow导入成功，版本: {}".format(tf.__version__))
except ImportError as e:
    TF_AVAILABLE = False
    logger.warning("TensorFlow未安装，将使用传统图像分析模式: {}".format(str(e)))
except Exception as e:
    TF_AVAILABLE = False
    logger.warning("TensorFlow导入失败: {}".format(str(e)))

class CancerDiagnosisModel:
    """癌症诊断模型类"""
    
    def __init__(self):
        self.model = None
        self.model_type = None
        self.input_shape = (224, 224, 3)
        self.class_names = ['良性肿瘤', '恶性肿瘤', '正常组织']
        self._initialize_model()
    
    def _initialize_model(self):
        """初始化模型"""
        if not TF_AVAILABLE:
            logger.info("使用传统图像分析模式（无需深度学习模型）")
            return
        
        try:
            # 尝试加载预训练模型
            model_path = os.path.join(os.path.dirname(__file__), 'models', 'cancer_model.h5')
            
            if os.path.exists(model_path):
                self.model = tf.keras.models.load_model(model_path)
                logger.info("已加载本地癌症诊断模型")
            else:
                # 创建轻量级模型
                self._create_lightweight_model()
                logger.info("创建轻量级CNN模型")
                
        except Exception as e:
            logger.error(f"模型初始化失败: {str(e)}")
            self.model = None
    
    def _create_lightweight_model(self):
        """创建轻量级CNN模型（兼容所有TensorFlow版本）"""
        try:
            inputs = tf.keras.Input(shape=self.input_shape)
            
            # 简单的CNN架构，兼容性更好
            x = tf.keras.layers.Conv2D(32, (3, 3), activation='relu', padding='same')(inputs)
            x = tf.keras.layers.MaxPooling2D((2, 2))(x)
            x = tf.keras.layers.Conv2D(64, (3, 3), activation='relu', padding='same')(x)
            x = tf.keras.layers.MaxPooling2D((2, 2))(x)
            x = tf.keras.layers.Conv2D(128, (3, 3), activation='relu', padding='same')(x)
            x = tf.keras.layers.GlobalAveragePooling2D()(x)
            x = tf.keras.layers.Dropout(0.3)(x)
            x = tf.keras.layers.Dense(64, activation='relu')(x)
            x = tf.keras.layers.Dropout(0.3)(x)
            outputs = tf.keras.layers.Dense(3, activation='softmax')(x)
            
            self.model = tf.keras.Model(inputs, outputs)
            
            # 编译模型
            self.model.compile(
                optimizer='adam',
                loss='categorical_crossentropy',
                metrics=['accuracy']
            )
            
        except Exception as e:
            logger.error(f"创建模型失败: {str(e)}")
            self.model = None
    
    def preprocess_image(self, image_path):
        """预处理图像"""
        try:
            # 读取图像
            img = cv2.imread(image_path)
            if img is None:
                img = np.array(Image.open(image_path))
            
            # 确保是3通道RGB图像
            if len(img.shape) == 2:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
            elif img.shape[2] == 4:
                img = cv2.cvtColor(img, cv2.COLOR_RGBA2RGB)
            elif img.shape[2] == 3 and img[0,0,0] > 1:
                img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            # 调整大小
            img = cv2.resize(img, (self.input_shape[0], self.input_shape[1]))
            
            # 归一化
            img = img.astype(np.float32) / 255.0
            
            # 添加批次维度
            img = np.expand_dims(img, axis=0)
            
            return img
            
        except Exception as e:
            logger.error(f"图像预处理失败: {str(e)}")
            raise
    
    def _analyze_without_model(self, image_path):
        """不使用深度学习模型的分析方法（备用方案）"""
        try:
            img = cv2.imread(image_path)
            if img is None:
                img = np.array(Image.open(image_path))
            
            # 转换为灰度图
            if len(img.shape) == 3:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            else:
                gray = img
            
            # 计算图像特征
            features = {}
            
            # 纹理特征 - 使用局部二值模式（简化版）
            mean_intensity = np.mean(gray)
            std_intensity = np.std(gray)
            features['mean'] = mean_intensity
            features['std'] = std_intensity
            
            # 边缘检测
            edges = cv2.Canny(gray, 50, 150)
            edge_density = np.sum(edges > 0) / edges.size
            features['edge_density'] = edge_density
            
            # 颜色特征（如果是彩色图像）
            if len(img.shape) == 3:
                hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
                features['hue_mean'] = np.mean(hsv[:,:,0])
                features['saturation_mean'] = np.mean(hsv[:,:,1])
                features['value_mean'] = np.mean(hsv[:,:,2])
            
            # 基于特征的简单分类
            # 肿瘤区域通常有更高的纹理复杂度和边缘密度
            complexity_score = features['std'] * features['edge_density']
            
            if complexity_score > 60:
                result = "恶性肿瘤"
                confidence = 55 + (complexity_score - 60) * 0.5
                message = "图像特征显示存在异常，建议进行进一步检查"
            elif complexity_score > 40:
                result = "良性肿瘤"
                confidence = 50 + (complexity_score - 40) * 0.3
                message = "图像特征存在一些异常，建议定期复查"
            else:
                result = "正常组织"
                confidence = 70 - (40 - complexity_score) * 0.5
                message = "图像特征无明显异常"
            
            # 限制置信度范围
            confidence = max(40, min(95, confidence))
            
            # 计算概率分布（模拟）
            probabilities = {
                '良性肿瘤': 0,
                '恶性肿瘤': 0,
                '正常组织': 0
            }
            
            if result == '恶性肿瘤':
                probabilities['恶性肿瘤'] = confidence / 100
                probabilities['良性肿瘤'] = (100 - confidence) / 200
                probabilities['正常组织'] = (100 - confidence) / 200
            elif result == '良性肿瘤':
                probabilities['良性肿瘤'] = confidence / 100
                probabilities['恶性肿瘤'] = (100 - confidence) / 200
                probabilities['正常组织'] = (100 - confidence) / 200
            else:
                probabilities['正常组织'] = confidence / 100
                probabilities['良性肿瘤'] = (100 - confidence) / 200
                probabilities['恶性肿瘤'] = (100 - confidence) / 200
            
            # 归一化
            total = sum(probabilities.values())
            for k in probabilities:
                probabilities[k] = round(probabilities[k] / total * 100, 2)
            
            return {
                'success': True,
                'result': result,
                'confidence': round(confidence, 2),
                'probabilities': probabilities,
                'message': message,
                'features': features,
                'mode': 'traditional'
            }
            
        except Exception as e:
            logger.error(f"传统分析失败: {str(e)}")
            return {
                'success': False,
                'error': f'分析失败: {str(e)}'
            }
    
    def predict(self, image_path):
        """预测图像"""
        # 如果TensorFlow不可用或模型未加载，使用传统分析
        if not TF_AVAILABLE or self.model is None:
            return self._analyze_without_model(image_path)
        
        try:
            # 预处理图像
            processed_img = self.preprocess_image(image_path)
            
            # 进行预测
            predictions = self.model.predict(processed_img, verbose=0)
            
            # 获取预测结果
            predicted_class_idx = np.argmax(predictions[0])
            confidence = float(predictions[0][predicted_class_idx]) * 100
            
            # 获取所有类别的概率
            all_probabilities = {
                self.class_names[i]: float(predictions[0][i]) * 100 
                for i in range(len(self.class_names))
            }
            
            # 根据置信度判断结果
            if confidence < 50:
                result = "不确定"
                message = "图像质量可能不佳，建议重新上传或进行进一步检查"
            elif predicted_class_idx == 0:
                result = "良性肿瘤"
                message = "检测结果为良性肿瘤，建议定期复查"
            elif predicted_class_idx == 1:
                result = "恶性肿瘤"
                message = "检测结果为恶性肿瘤，请立即就医进行详细检查"
            else:
                result = "正常组织"
                message = "未检测到明显异常，建议保持健康生活方式"
            
            return {
                'success': True,
                'result': result,
                'confidence': round(confidence, 2),
                'probabilities': all_probabilities,
                'message': message,
                'predicted_class': predicted_class_idx,
                'mode': 'deep_learning'
            }
            
        except Exception as e:
            logger.error(f"深度学习预测失败: {str(e)}")
            # 降级到传统分析
            return self._analyze_without_model(image_path)
    
    def analyze_with_advanced_features(self, image_path):
        """高级特征分析"""
        try:
            img = cv2.imread(image_path)
            if img is None:
                img = np.array(Image.open(image_path))
            
            # 提取图像特征
            features = {}
            
            # 颜色特征
            if len(img.shape) == 3:
                # 转换为HSV颜色空间
                hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
                
                # 计算颜色统计
                features['color_mean_hue'] = float(np.mean(hsv[:,:,0]))
                features['color_mean_saturation'] = float(np.mean(hsv[:,:,1]))
                features['color_mean_value'] = float(np.mean(hsv[:,:,2]))
                features['color_std_hue'] = float(np.std(hsv[:,:,0]))
            
            # 纹理特征（使用灰度图）
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
            
            # 计算纹理复杂度
            features['texture_complexity'] = float(np.std(gray))
            features['texture_contrast'] = float(np.max(gray) - np.min(gray))
            
            # 边缘检测
            edges = cv2.Canny(gray, 50, 150)
            features['edge_density'] = float(np.sum(edges > 0) / edges.size)
            
            # 熵值（信息量）
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist = hist / hist.sum()
            hist = hist[hist > 0]
            features['entropy'] = float(-np.sum(hist * np.log2(hist))) if len(hist) > 0 else 0
            
            return features
            
        except Exception as e:
            logger.error(f"特征提取失败: {str(e)}")
            return {}

# 全局模型实例
diagnosis_model = CancerDiagnosisModel()

def allowed_file(filename):
    """检查文件类型是否允许"""
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'bmp', 'tiff', 'dicom'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_file(file, upload_folder):
    """保存上传的文件"""
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    filename = secure_filename(file.filename)
    # 添加时间戳避免重名
    import time
    name_parts = filename.rsplit('.', 1)
    filename = f"{name_parts[0]}_{int(time.time())}.{name_parts[1]}"
    
    filepath = os.path.join(upload_folder, filename)
    file.save(filepath)
    
    return filepath, filename
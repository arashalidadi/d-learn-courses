import numpy as np
import pandas as pd
import statsmodels.api as sm
import matplotlib.pyplot as plt
from sklearn.metrics import roc_curve, auc

# ۱. تولید داده مصنوعی (بدون نیاز به فایل خارجی)
np.random.seed(42)
n_samples = 200

# دو ویژگی فرضی: مثلاً ساعت مطالعه و نمره پیشین
study_hours = np.random.normal(5, 2, n_samples)
prev_score = np.random.normal(14, 3, n_samples)

# ساخت متغیر هدف (قبولی: ۱، مردودی: ۰) بر اساس یک رابطه منطقی + کمی نویز
logit_p = -6 + 0.8 * study_hours + 0.25 * prev_score + np.random.normal(0, 1, n_samples)
prob = 1 / (1 + np.exp(-logit_p))
passed = (prob > 0.5).astype(int)

# قرار دادن داده‌ها در دیتافریم
df = pd.DataFrame({
    'study_hours': study_hours,
    'prev_score': prev_score,
    'passed': passed
})

# ۲. آماده‌سازی داده‌ها و آموزش مدل با Statsmodels
X = df[['study_hours', 'prev_score']]
X = sm.add_constant(X)  # افزودن عرض از مبدأ (Intercept)
y = df['passed']

model = sm.Logit(y, X)
result = model.fit()

# ۳. نمایش جدول خلاصه مدل (شامل ضرایب و P-value)
print(result.summary())

# پیش‌بینی احتمال‌ها روی داده
df['pred_prob'] = result.predict(X)

# ۴. رسم نمودارهای ضروری
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

# نمودار اول: منحنی سیگموئید (احتمال قبولی بر اساس ساعت مطالعه)
sorted_df = df.sort_values('study_hours')
axes[0].scatter(df['study_hours'], df['passed'], alpha=0.4, label='Actual Data (0 or 1)')
axes[0].scatter(df['study_hours'], df['pred_prob'], color='red', s=15, label='Predicted Probability')
axes[0].set_title('Logistic Regression Probabilities')
axes[0].set_xlabel('Study Hours')
axes[0].set_ylabel('Probability of Passing')
axes[0].legend()
axes[0].grid(True, linestyle='--', alpha=0.5)

# نمودار دوم: منحنی ROC برای ارزیابی قدرت تفکیک مدل
fpr, tpr, _ = roc_curve(y, df['pred_prob'])
roc_auc = auc(fpr, tpr)

axes[1].plot(fpr, tpr, color='darkorange', lw=2, label=f'ROC Curve (AUC = {roc_auc:.2f})')
axes[1].plot([0, 1], [0, 1], color='navy', lw=1, linestyle='--')
axes[1].set_title('ROC Curve')
axes[1].set_xlabel('False Positive Rate')
axes[1].set_ylabel('True Positive Rate')
axes[1].legend(loc='lower right')
axes[1].grid(True, linestyle='--', alpha=0.5)

plt.tight_layout()
plt.show()
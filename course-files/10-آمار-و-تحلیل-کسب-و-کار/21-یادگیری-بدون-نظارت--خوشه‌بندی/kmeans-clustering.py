import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
import matplotlib.pyplot as plt
import seaborn as sns

# ساخت داده ساختگی
np.random.seed(42)
n_customers = 2000
data = {
    'CustomerID': range(1, n_customers + 1),
    'Recency': np.random.randint(1, 365, size=n_customers),  # روز
    'Frequency': np.random.poisson(lam=10, size=n_customers),  # دفعات
    'Monetary': np.random.normal(loc=1000, scale=300, size=n_customers)  # مبلغ
}
df = pd.DataFrame(data)
df['Monetary'] = df['Monetary'].clip(lower=100)  # جلوگیری از مقادیر منفی

plt.hist(df["Frequency"])
plt.show()

# نرمال‌سازی
scaler = StandardScaler()
rfm_scaled = scaler.fit_transform(df[['Recency', 'Frequency', 'Monetary']])

plt.hist(pd.DataFrame(rfm_scaled)[1])
plt.show()

# انتخاب تعداد خوشه‌ها با Elbow method
inertia = []
for k in range(1, 10):
    km = KMeans(n_clusters=k, random_state=42)
    km.fit(rfm_scaled)
    inertia.append(km.inertia_)

# رسم نمودار Elbow
plt.figure(figsize=(6,4))
plt.plot(range(1, 10), inertia, marker='o')
plt.xlabel('number of clusters (k)')
plt.ylabel('Inertia')
plt.ylim([0, 6500])
plt.title('Elbow')
plt.show()

# خوشه‌بندی نهایی
kmeans = KMeans(n_clusters=3, random_state=42)
df['Cluster'] = kmeans.fit_predict(rfm_scaled)

cluster_summary = df.groupby('Cluster')[['Recency', 'Frequency', 'Monetary']].mean().round(1)
cluster_summary

# کاهش ابعاد برای نمایش
from sklearn.decomposition import PCA

pca = PCA(n_components=2)
reduced = pca.fit_transform(rfm_scaled)
df['PCA1'] = reduced[:, 0]
df['PCA2'] = reduced[:, 1]

# رسم نمودار خوشه‌ها
plt.figure(figsize=(8,6))
sns.scatterplot(data=df, x='PCA1', y='PCA2', hue='Cluster', palette='Set2', s=100, alpha = .65)
plt.title('نمایش خوشه‌های مشتریان با PCA')
plt.show()

##############################


# میانگین ویژگی‌ها برای هر خوشه

cluster_spopulation = df.groupby('Cluster')[['CustomerID']].count()
cluster_spopulation
cluster_summary = df.groupby('Cluster')[['Recency', 'Frequency', 'Monetary']].mean()
cluster_summary = cluster_summary.reset_index()
cluster_summary


########### radar chart

from sklearn.preprocessing import MinMaxScaler

scaler = StandardScaler()
cluster_scaled = scaler.fit_transform(cluster_summary[['Recency', 'Frequency', 'Monetary']])
cluster_scaled_df = pd.DataFrame(cluster_scaled, columns=['Recency', 'Frequency', 'Monetary'])
cluster_scaled_df['Cluster'] = cluster_summary['Cluster']

import matplotlib.pyplot as plt
import numpy as np

# ویژگی‌ها
categories = ['Recency', 'Frequency', 'Monetary']
N = len(categories)

# زاویه‌ها
angles = [n / float(N) * 2 * np.pi for n in range(N)]
angles += angles[:1]  # بستن دایره

# تنظیم نمودار
plt.figure(figsize=(8, 8))
for i, row in cluster_scaled_df.iterrows():
    values = row[categories].tolist()
    values += values[:1]  # بستن دایره
    plt.polar(angles, values, label=f'Cluster {int(row["Cluster"])}')
    plt.fill(angles, values, alpha=0.1)

# برچسب‌ها
plt.xticks(angles[:-1], categories)
plt.title('نمودار عنکبوتی برای ویژگی‌های خوشه‌ها', size=14)
plt.legend(loc='upper right', bbox_to_anchor=(1.2, 1.1))
plt.show()


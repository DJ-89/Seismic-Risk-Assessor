import pandas as pd
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_class_weight
import joblib
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix

print("Loading earthquake data...")
df = pd.read_csv('phivolcs_earthquake_data.csv')

# Process the data
print("Processing data...")
numeric_cols = ['Latitude', 'Longitude', 'Depth_In_Km', 'Magnitude']
for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors='coerce')

essential_cols = ['Latitude', 'Longitude', 'Depth_In_Km', 'Magnitude']
df = df.dropna(subset=essential_cols)

# Create target variable BEFORE using magnitude in features
df['is_significant'] = (df['Magnitude'] >= 4.0).astype(int)

print(f"Dataset shape: {df.shape}")
print(f"Significant earthquakes (≥4.0): {df['is_significant'].sum()}")
print(f"Not significant: {len(df) - df['is_significant'].sum()}")
print(f"Percentage significant: {df['is_significant'].mean()*100:.2f}%")

# Create features WITHOUT any magnitude-related information
print("Creating additional features...")
df['distance_from_center'] = np.sqrt((df['Latitude'] - 14.5995)**2 + (df['Longitude'] - 120.9842)**2)
df['latitude_longitude_interaction'] = df['Latitude'] * df['Longitude']
df['depth_latitude_interaction'] = df['Depth_In_Km'] * df['Latitude']
df['depth_longitude_interaction'] = df['Depth_In_Km'] * df['Longitude']
df['depth_normalized'] = df['Depth_In_Km'] / df['Depth_In_Km'].max()

# Define features WITHOUT any magnitude-related information
feature_columns = [
    'Latitude', 'Longitude', 'Depth_In_Km',
    'distance_from_center', 'latitude_longitude_interaction',
    'depth_latitude_interaction', 'depth_longitude_interaction', 'depth_normalized'
]

# Prepare the feature matrix X and target y
X = df[feature_columns]  # DON'T include original 'Magnitude' or any magnitude-derived features as features
y = df['is_significant']

# Fill any remaining NaN values
X = X.fillna(X.mean())

# Scale features
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

# Split the data
X_train, X_test, y_train, y_test = train_test_split(
    X_scaled, y, test_size=0.2, random_state=42, stratify=y
)

# Calculate class weights to handle imbalance
class_weights = compute_class_weight('balanced', classes=np.unique(y), y=y)
class_weight_dict = dict(zip(np.unique(y), class_weights))
print(f"Class weights: {class_weight_dict}")

# Train the XGBoost model with proper class balancing
print("Training XGBoost model...")
model = XGBClassifier(
    n_estimators=300,
    max_depth=3,
    learning_rate=0.05,
    subsample=0.9,
    colsample_bytree=0.7,
    min_child_weight=20,
    scale_pos_weight=4,     # LOWER THAN BEFORE
    early_stopping_rounds=30,
    eval_metric="logloss",
    random_state=42,
    n_jobs=-1
)



model.fit(
    X_train, y_train,
    eval_set=[(X_test, y_test)]
)




# Evaluate the model
y_pred = model.predict(X_test)
print("\nClassification Report:")
print(classification_report(y_test, y_pred))
print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))

# Show prediction probabilities to check for overconfidence
y_pred_proba = model.predict_proba(X_test)
print(f"\nPrediction probabilities sample (first 10):")
for i in range(min(10, len(y_pred_proba))):
    print(f"True: {y_test.iloc[i]}, Pred: {y_pred[i]}, Prob: {y_pred_proba[i]}")

# Check for overconfidence
high_confidence_predictions = (y_pred_proba.max(axis=1) > 0.95).mean()
print(f"\nPercentage of predictions with >95% confidence: {high_confidence_predictions*100:.2f}%")

# Save the model, scaler, and feature columns
print("Saving model, scaler, and feature columns...")
joblib.dump(model, 'earthquake_model_improved.pkl')
joblib.dump(scaler, 'scaler.pkl')
joblib.dump(feature_columns, 'feature_columns.pkl')

print("Model training completed successfully!")
from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS
import pandas as pd
import numpy as np
import joblib
import os
import warnings
warnings.filterwarnings('ignore')

app = Flask(__name__, template_folder='.')
CORS(app)

@app.route('/')
def home():
    return render_template('index.html')

# Load model, scaler, and feature columns
model = None
scaler = None
feature_columns = None

try:
    model = joblib.load('earthquake_model_improved.pkl')
    scaler = joblib.load('scaler.pkl')
    feature_columns = joblib.load('feature_columns.pkl')
    print(f"✅ Model loaded: {model is not None}")
    print(f"✅ Scaler loaded: {scaler is not None}")
    print(f"✅ Feature columns: {feature_columns}")
    print(f"✅ Number of features: {len(feature_columns) if feature_columns else 0}")
except FileNotFoundError as e:
    print(f"❌ File not found: {e}")
except Exception as e:
    print(f"❌ Error loading files: {e}")

# Load earthquake data
def load_earthquake_data():
    try:
        df = pd.read_csv('phivolcs_earthquake_data.csv')
        df = df.head(10000).copy()

        numeric_cols = ['Latitude', 'Longitude', 'Depth_In_Km', 'Magnitude']
        for col in numeric_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        essential_cols = ['Latitude', 'Longitude', 'Depth_In_Km', 'Magnitude']
        df = df.dropna(subset=essential_cols)

        df = df.rename(columns={
            'Latitude': 'latitude',
            'Longitude': 'longitude',
            'Depth_In_Km': 'depth',
            'Magnitude': 'magnitude'
        })

        df['significant'] = (df['magnitude'] >= 4.0).astype(int)

        return df
    except FileNotFoundError:
        print("Earthquake data file not found. Using sample data.")
        sample_data = {
            'latitude': np.random.uniform(4, 20, 1000),
            'longitude': np.random.uniform(116, 128, 1000),
            'depth': np.random.uniform(1, 700, 1000),
            'magnitude': np.random.uniform(1, 8, 1000),
            'significant': np.random.choice([0, 1], size=1000, p=[0.8, 0.2])
        }
        return pd.DataFrame(sample_data)

earthquake_data = load_earthquake_data()

def engineer_features_for_prediction(latitude, longitude, depth):
    """
    Create features that match the training features - NO MAGNITUDE DERIVED FEATURES
    """
    # Calculate depth normalization based on the training data
    depth_max = earthquake_data['depth'].max() if 'depth' in earthquake_data.columns else 700.0

    features_dict = {
        'Latitude': latitude,
        'Longitude': longitude,
        'Depth_In_Km': depth,
        'distance_from_center': np.sqrt((latitude - 14.5995)**2 + (longitude - 120.9842)**2),
        'latitude_longitude_interaction': latitude * longitude,
        'depth_latitude_interaction': depth * latitude,
        'depth_longitude_interaction': depth * longitude,
        'depth_normalized': depth / depth_max
    }

    return features_dict

@app.route('/api/predict', methods=['POST'])
def predict_earthquake():
    """Make earthquake significance prediction"""
    try:
        data = request.json
        print(f"Received: {data}")

        latitude = float(data['latitude'])
        longitude = float(data['longitude'])
        depth = float(data.get('depth', 10.0))
        magnitude = float(data.get('magnitude', 4.0))  # For reference only, not used in features

        print(f"Inputs: lat={latitude}, lon={longitude}, depth={depth}, mag={magnitude}")

        # Create features without any magnitude-derived features
        features_dict = engineer_features_for_prediction(latitude, longitude, depth)

        # Create DataFrame with the features
        X_input = pd.DataFrame([features_dict])

        # Reorder columns to match the training order
        X_input = X_input.reindex(columns=feature_columns, fill_value=0)

        print(f"Feature values: {X_input.values}")

        # Scale the features
        if scaler is not None:
            X_input_scaled = scaler.transform(X_input)
            print(f"Scaled features: {X_input_scaled}")
        else:
            return jsonify({'error': 'Scaler not loaded'}), 500

        # Make prediction
        if model is not None:
            prediction_proba = model.predict_proba(X_input_scaled)[0]

            print(f"Prediction probabilities: {prediction_proba}")
            print(f"Probability of significant: {prediction_proba[1]:.6f}")

            # Determine prediction based on probability
            prediction = int(prediction_proba[1] > 0.5)  # Standard 0.5 threshold
            confidence = float(prediction_proba[1]) if prediction == 1 else float(prediction_proba[0])

            print(f"Magnitude: {magnitude}, Probability: {prediction_proba[1]:.6f}, Prediction: {prediction}")
        else:
            return jsonify({'error': 'Model not loaded'}), 500

        # Generate safety recommendations
        if prediction == 1:
            safety_recommendations = [
                "🚨 <strong>Drop, Cover, and Hold</strong> - Take cover under a sturdy desk or table",
                "🚪 Keep <strong>exit routes clear</strong> and know your evacuation plan",
                "📱 Stay updated with <strong>PHIVOLCS alerts</strong> and local emergency services",
                "📦 Prepare <strong>emergency kit</strong> with water, food, flashlight, and first aid",
                "🏗️ Check <strong>building safety</strong> and retrofit if necessary"
            ]
        else:
            safety_recommendations = [
                "✅ <strong>Remain calm</strong> - This is a minor seismic event",
                "📊 Continue <strong>monitoring</strong> for updates from PHIVOLCS",
                "🏠 Check for <strong>minor damages</strong> in your immediate area",
                "📞 Inform <strong>local authorities</strong> if you notice any issues"
            ]

        result = {
            'is_significant': bool(prediction),
            'confidence': confidence,
            'location': {
                'latitude': latitude,
                'longitude': longitude,
                'depth': depth,
                'magnitude': magnitude
            },
            'safety_recommendations': safety_recommendations
        }

        print(f"Final result: {result}")
        return jsonify(result)

    except Exception as e:
        print(f"Prediction error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Prediction failed: {str(e)}'}), 500

if __name__ == '__main__':
    print("Starting server...")
    print(f"Model loaded: {model is not None}")
    print(f"Scaler loaded: {scaler is not None}")
    print(f"Feature columns loaded: {feature_columns is not None}")
    port = int(os.environ.get('PORT', 8000))  
    app.run(host='0.0.0.0', port=port, debug=False)  
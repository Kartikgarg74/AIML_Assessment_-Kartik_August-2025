import pandas as pd
from darts import TimeSeries
from darts.models import ExponentialSmoothing
from darts.metrics import mape
from darts.dataprocessing.transformers import Scaler
from sklearn.preprocessing import MinMaxScaler
import logging

logger = logging.getLogger(__name__)

class PredictiveModel:
    def __init__(self, model_type='ExponentialSmoothing'):
        self.model_type = model_type
        self.model = None
        self.scaler = MinMaxScaler()

    def load_and_prepare_data(self, file_path: str, metric: str) -> TimeSeries:
        df = pd.read_csv(file_path)
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values(by='date')
        
        # Assuming the CSV columns are in a fixed order or have known names
        # For campaign_daily.csv, let's assume the columns are:
        # campaign_id, date, impressions, clicks, ctr, conversions, roas, ...
        # We need to map the generic 'metric' to the actual column name in the CSV
        
        # For simplicity, let's assume the metric names directly correspond to column names
        # You might need a more robust mapping here if column names are different
        if metric == 'CTR':
            data_col = 'ctr'
        elif metric == 'ROAS':
            data_col = 'roas'
        else:
            raise ValueError(f"Unsupported metric: {metric}")

        # For now, let's aggregate by date to get a single time series for the metric
        # In a real scenario, you might want to train a model per campaign_id
        daily_data = df.groupby('date')[data_col].mean().reset_index()
        
        series = TimeSeries.from_dataframe(daily_data, 'date', data_col)
        
        # Scale the data
        scaled_series = Scaler(self.scaler).fit_transform(series)
        logger.info(f"Data loaded and prepared for {metric}.")
        return scaled_series

    def train_model(self, series: TimeSeries):
        if self.model_type == 'ExponentialSmoothing':
            self.model = ExponentialSmoothing()
        else:
            raise ValueError(f"Unsupported model type: {self.model_type}")
        
        self.model.fit(series)
        logger.info(f"Model trained using {self.model_type}.")

    def predict(self, n_steps: int) -> TimeSeries:
        if self.model is None:
            raise ValueError("Model not trained. Call train_model first.")
        
        prediction = self.model.predict(n_steps)
        # Inverse transform the prediction
        inverted_prediction = Scaler(self.scaler).inverse_transform(prediction)
        logger.info(f"Prediction generated for {n_steps} steps.")
        return inverted_prediction

    def evaluate_model(self, series: TimeSeries, historical_steps: int = 30):
        # For evaluation, we'll split the series into train and validation
        train_series, val_series = series[:-historical_steps], series[-historical_steps:]
        
        # Retrain the model on the training part
        self.train_model(train_series)
        
        # Predict on the validation set
        forecast = self.predict(len(val_series))
        
        # Calculate MAPE
        score = mape(val_series, forecast)
        logger.info(f"Model evaluation (MAPE): {score:.2f}%")
        return score

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    # Example Usage:
    model = PredictiveModel()
    
    # Load and prepare data for CTR
    ctr_series = model.load_and_prepare_data('data/campaign_daily.csv', 'CTR')
    
    # Train the model
    model.train_model(ctr_series)
    
    # Evaluate the model
    model.evaluate_model(ctr_series)
    
    # Make a prediction for the next 7 days
    future_prediction = model.predict(7)
    logger.info(f"Future CTR prediction for next 7 days:\n{future_prediction}")

    # Load and prepare data for ROAS
    roas_series = model.load_and_prepare_data('data/campaign_daily.csv', 'ROAS')
    
    # Train the model
    model.train_model(roas_series)
    
    # Evaluate the model
    model.evaluate_model(roas_series)
    
    # Make a prediction for the next 7 days
    future_prediction = model.predict(7)
    logger.info(f"Future ROAS prediction for next 7 days:\n{future_prediction}")
from ultralytics import YOLO

model1 = YOLO("d:/Deepankar Sharma/Flipkart Website/Backend/models/traffic_light_detector.pt")
print("traffic_light_detector classes:", model1.names)

model2 = YOLO("d:/Deepankar Sharma/Flipkart Website/Backend/models/stopline_detector.pt")
print("stopline_detector classes:", model2.names)

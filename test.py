# save as test_webcam.py and run it
import cv2
cap = cv2.VideoCapture(0)
ret, frame = cap.read()
cap.release()
print("Webcam OK" if ret else "WEBCAM FAILED — check permissions")
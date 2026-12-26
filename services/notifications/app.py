import os, time
from flask import Flask, jsonify, request
app=Flask(__name__)
SERVICE='notifications'
@app.get('/health')
def health(): return jsonify(service=SERVICE,status='ok',version='v1',time=time.time())
@app.get('/ready')
def ready(): return jsonify(service=SERVICE,ready=True)
@app.post('/internal/command')
def command():
    return jsonify(service=SERVICE,status='accepted',command=request.get_json(silent=True) or {})

from flask import Flask, request, render_template

app = Flask(__name__)

@app.route('/')
def hello_world():
  return render_template("base.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        return 'success!'
    else:
        return render_template('login.html')

if __name__ == '__main__':
    app.run()
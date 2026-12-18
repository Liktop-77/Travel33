import os,sys,threading,webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
from werkzeug.serving import make_server
from app import app,seed_demo,root

def main():
    window=tk.Tk()
    window.title('В пути')
    window.configure(bg='#092443')
    window.resizable(False,False)
    window.iconbitmap(str(root/'static/logo.ico'))
    try:
        folder=Path(os.environ['LOCALAPPDATA'])/'Travel33'
        folder.mkdir(parents=True,exist_ok=True)
        path=folder/'travel.sqlite'
        app.config['DATABASE']=path
        if not path.exists():
            with app.app_context():
                seed_demo()
        server=make_server('127.0.0.1',0,app,threaded=True)
        url=f'http://127.0.0.1:{server.server_port}/'
        threading.Thread(target=server.serve_forever,daemon=True).start()
    except Exception as e:
        messagebox.showerror('Ошибка запуска',str(e))
        return
    def label(text,size,color):
        tk.Label(window,text=text,bg='#092443',fg=color,font=('Segoe UI',size)).pack(pady=5)
    logo=tk.PhotoImage(file=str(root/'static/logo.png')).subsample(4)
    tk.Label(window,image=logo,bg='#092443').pack(pady=(24,0))
    label('В пути',23,'white')
    label('Маршрут и бюджет поездки',12,'#b7dafa')
    def launch():
        webbrowser.open(url)
    tk.Button(window,text='Открыть в браузере',command=launch,bg='#71e6dc',fg='#092443',font=('Segoe UI',12,'bold'),relief='flat',padx=28,pady=9).pack(pady=14)
    label(url,11,'white')
    label('     Закройте это окно, чтобы остановить приложение.     ',10,'#b7dafa')
    window.after(400,launch)
    window.mainloop()
    server.shutdown()
if __name__=='__main__':
    main()


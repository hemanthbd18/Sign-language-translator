# Importing Libraries
import numpy as np
import math
import cv2
import threading
import os, sys
import traceback
import pyttsx3
from keras.models import load_model
from cvzone.HandTrackingModule import HandDetector
from string import ascii_uppercase
import enchant
ddd=enchant.Dict("en-US")
hd = HandDetector(maxHands=1)
hd2 = HandDetector(maxHands=1)
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageDraw
import speech_recognition as sr
from googletrans import Translator
from gtts import gTTS
from playsound import playsound
import tempfile

from PIL import Image, ImageTk, ImageDraw, ImageFilter
import tkinter as tk
from tkinter import ttk
from vosk import Model, KaldiRecognizer
import sounddevice as sd
import json


offset=29

os.environ["THEANO_FLAGS"] = "device=cuda, assert_no_cpu_op=True"

def load_word_dictionary(filepath="words.txt"):
    word_list = []
    try:
        with open(filepath, "r") as f:
            for w in f:
                w = w.strip().lower()
                if w:
                    word_list.append(w)
    except FileNotFoundError:
        print("words.txt not found! Only enchant + suggestions.txt will work.")

    return sorted(word_list)


def load_context_suggestions(filepath="suggestions.txt"):
    suggestions = {}
    try:
        with open(filepath, "r") as f:
            for line in f:
                if "=" in line:
                    key, values = line.strip().split("=", 1)
                    suggestions[key.strip().lower()] = [v.strip() for v in values.split("|")]
    except FileNotFoundError:
        print("suggestions.txt not found! Only dictionary suggestions will work.")
    return suggestions



def get_hybrid_suggestions(word, context_suggestions, word_dict, spell_checker, max_suggestions=4):
    word = word.lower().strip()
    if not word:
        return [" "] * max_suggestions, "none"

    # 1️⃣ suggestions.txt — FULL PHRASES  
    if word in context_suggestions:
        phrases = context_suggestions[word][:max_suggestions]
        return phrases + [" "] * (max_suggestions - len(phrases)), "context"

    # 2️⃣ Dictionary prefix suggestions (words.txt)
    prefix_matches = [w for w in word_dict if w.startswith(word)]
    if prefix_matches:
        return prefix_matches[:max_suggestions], "dictionary-prefix"

    # 3️⃣ enchant fallback
    if spell_checker.check(word) is False:
        sug = spell_checker.suggest(word)
        if sug:
            return sug[:max_suggestions], "dictionary"

    # 4️⃣ Nothing found
    return [" "] * max_suggestions, "none"




# Application :

class Application:

    def __init__(self):
        self.vs = cv2.VideoCapture(0)
        self.current_image = None
        self.model = load_model('cnn8grps_rad1_model.h5')
        self.speak_engine=pyttsx3.init()
        self.speak_engine.setProperty("rate",100)
        voices=self.speak_engine.getProperty("voices")
        self.speak_engine.setProperty("voice",voices[0].id)
        # VOSK setup (offline speech recognition)
        self.vosk_model = Model("vosk-model-small-en-us-0.15")
        self.vosk_recognizer = KaldiRecognizer(self.vosk_model, 16000)


        self.ct = {}
        self.ct['blank'] = 0
        self.blank_flag = 0
        self.space_flag=False
        self.next_flag=True
        self.prev_char=""
        self.count=-1
        self.ten_prev_char=[]
        

        for i in range(10):
            self.ten_prev_char.append(" ")


        for i in ascii_uppercase:
            self.ct[i] = 0
        print("Loaded model from disk")

        self.context_suggestions = load_context_suggestions()
        self.spell_checker = ddd  
        self.word_dict = load_word_dictionary()

        self.root = tk.Tk()
        self.root.title("Real Time Sign Language Translator")
        self.root.protocol('WM_DELETE_WINDOW', self.destructor)
        self.root.geometry("1300x700")
        self.root.configure(bg="#1C1C1C")

        self.T = tk.Label(self.root, text="Real Time Sign Language Translator",
                        font=("Times New Roman", 32, "bold"), bg="#1c1c1c", fg="#f39c12")
        self.T.place(x=100, y=0, width=1300, height=50)

        camera_canvas = tk.Canvas(
            self.root,
            width=750,
            height=480,
            bg="#1C1C1C",
            highlightthickness=0
        )
        camera_canvas.place(x=80, y=70)

        r = 25  
        camera_canvas.create_arc((0, 0, r*2, r*2), start=90, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_arc((750 - r*2, 0, 750, r*2), start=0, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_arc((0, 480 - r*2, r*2, 480), start=180, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_arc((750 - r*2, 480 - r*2, 750, 480), start=270, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_line(r, 0, 750 - r, 0, fill="#f39c12", width=3)
        camera_canvas.create_line(r, 480, 750 - r, 480, fill="#f39c12", width=3)
        camera_canvas.create_line(0, r, 0, 480 - r, fill="#f39c12", width=3)
        camera_canvas.create_line(750, r, 750, 480 - r, fill="#f39c12", width=3)

        
        self.panel = tk.Label(
            self.root,
            bg="#1C1C1C",
            fg="orange",
            text="🎥 Live Camera Feed",
            font=("Times New Roman", 18, "bold"),
            relief="flat"
        )
        self.panel.place(x=70, y=80, width=700, height=460)

        camera_canvas = tk.Canvas(
            self.root,
            width=720,
            height=480,
            bg="#1C1C1C",
            highlightthickness=0
        )
        camera_canvas.place(x=60, y=70)

        r = 25
        camera_canvas.create_arc((0, 0, r*2, r*2), start=90, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_arc((750 - r*2, 0, 750, r*2), start=0, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_arc((0, 480 - r*2, r*2, 480), start=180, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_arc((750 - r*2, 480 - r*2, 750, 480), start=270, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        camera_canvas.create_line(r, 0, 750 - r, 0, fill="#f39c12", width=3)
        camera_canvas.create_line(r, 480, 750 - r, 480, fill="#f39c12", width=3)
        camera_canvas.create_line(0, r, 0, 480 - r, fill="#f39c12", width=3)
        camera_canvas.create_line(750, r, 750, 480 - r, fill="#f39c12", width=3)

      
        self.panel = tk.Label(self.root, bg="#1C1C1C", relief="flat")
        self.panel.place(x=90, y=80, width=730, height=460)
        self.panel_text = tk.Label(
            self.panel, text="🎥 Live Camera Feed",
            font=("Times New Roman", 18, "bold"), fg="orange", bg="#1C1C1C"
        )
        self.panel_text.place(relx=0.5, rely=0.5, anchor="center")


       
        image_canvas = tk.Canvas(
            self.root,
            width=640,
            height=480,
            bg="#1C1C1C",
            highlightthickness=0
        )
        image_canvas.place(x=870, y=70)

        r = 25
        image_canvas.create_arc((0, 0, r*2, r*2), start=90, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        image_canvas.create_arc((640 - r*2, 0, 640, r*2), start=0, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        image_canvas.create_arc((0, 480 - r*2, r*2, 480), start=180, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        image_canvas.create_arc((640 - r*2, 480 - r*2, 640, 480), start=270, extent=90, outline="#f39c12", width=3, style=tk.ARC)
        image_canvas.create_line(r, 0, 640 - r, 0, fill="#f39c12", width=3)
        image_canvas.create_line(r, 480, 640 - r, 480, fill="#f39c12", width=3)
        image_canvas.create_line(0, r, 0, 480 - r, fill="#f39c12", width=3)
        image_canvas.create_line(640, r, 640, 480 - r, fill="#f39c12", width=3)

        
        img = Image.open("re1.jpg").resize((620, 460), Image.Resampling.LANCZOS)
        mask = Image.new("L", img.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([0, 0, img.size[0], img.size[1]], radius=25, fill=255)
        img.putalpha(mask)

        self.photo = ImageTk.PhotoImage(img)
        self.image_panel = tk.Label(self.root, image=self.photo, bg="#1C1C1C", relief="flat", bd=0)
        self.image_panel.place(x=880, y=80, width=620, height=460)
        self._img_ref = self.photo



        img = Image.open("re1.jpg")
        self.photo = ImageTk.PhotoImage(img)
        self.image_panel.config(image=self.photo)
       
        self._img_ref = self.photo

        self.panel2 = tk.Label(self.root) 


        
        self.T1 = tk.Label(self.root, text="Character : ", font=("Times New Roman", 24, "bold"),
                        fg="white", bg="#1C1C1C")
        self.T1.place(x=30, y=580)
        self.panel3 = tk.Label(self.root, font=("Courier", 20), fg="yellow", bg="#1C1C1C")
        self.panel3.place(x=250, y=580)

      
        self.T3 = tk.Label(self.root, text="Sentence : ", font=("Times New Roman", 24, "bold"),
                        fg="white", bg="#1C1C1C")
        self.T3.place(x=30, y=630)
        self.panel5 = tk.Label(self.root, font=("Times New Roman", 20), fg="yellow", bg="#1C1C1C")
        self.panel5.place(x=250, y=630)


        self.translator = Translator()

        
        self.language_map = {
            "Hindi": "hi",
            "Kannada": "kn",
            "Tamil": "ta",
            "Telugu": "te",
            "Malayalam": "ml",
            "Marathi": "mr",
            "Gujarati": "gu",
            "Bengali": "bn",
            "Punjabi": "pa",
            "Urdu": "ur",
            "Odia": "or",
            "Assamese": "as",
            "Nepali": "ne",
            "English": "en"
        }


        
        self.T4 = tk.Label(
            self.root, text="Suggestions : ", fg="red",
            font=("Times New Roman", 20, "bold"), bg="#1C1C1C"
        )
        self.T4.place(x=30, y=680)

       
        btn_style = {
            "font": ("Times New Roman", 16, "bold"),
            "height": 1,
            "width": 12,  
            "fg": "white",
            "bd": 0,
            "relief": "flat",
            "anchor": "center"
        }

       
        self.b1 = tk.Button(self.root, text="Word 1",bg="#3b4cca", **btn_style)
        self.b1.place(x=200, y=680, width=200, height=45)

        self.b2 = tk.Button(self.root, text="Word 2",bg="#3b4cca", **btn_style)
        self.b2.place(x=420, y=680, width=200, height=45)

        self.b3 = tk.Button(self.root, text="Word 3",bg="#3b4cca", **btn_style)
        self.b3.place(x=640, y=680, width=200, height=45)

        self.b4 = tk.Button(self.root, text="Word 4",bg="#3b4cca", **btn_style)
        self.b4.place(x=860, y=680, width=200, height=45)

       
        self.clear = tk.Button(
            self.root, text="Clear", bg="#85929E", 
            activebackground="#5D6D7E", **btn_style, command=self.clear_fun
        )
        self.clear.place(x=1300, y=680, width=200, height=45)

        self.speak = tk.Button(
            self.root, text="Speak", bg="#2E86C1", 
            activebackground="#1F618D", **btn_style, command=self.speak_fun
        )
        self.speak.place(x=1080, y=680, width=200, height=45)

      
        
        # self.voice_btn = tk.Button(
        #     self.root, text="Start Recording 🎤", bg="#28A745",
        #     activebackground="#1E8449", font=("Times New Roman", 16, "bold"),
        #     fg="white", bd=0, relief="flat",
        #     command=self.toggle_recording
        # )
        # self.voice_btn.place(x=860, y=740, width=200, height=45)
       
      
        self.translate_btn = tk.Button(
            self.root, text="Translate 🌐", bg="#8E44AD",
            activebackground="#6C3483", fg="white",
            font=("Times New Roman", 16, "bold"), bd=0, relief="flat",
            command=self.translate_text
        )
        # self.translate_btn.place(x=640, y=740, width=200, height=45)
        self.translate_btn.place(x=860, y=740, width=200, height=45)

        # Placeholder variable
        self.selected_language = tk.StringVar()
        self.selected_language.set("Translate To ▼")

        # Function: when a language is chosen
        def set_language(lang):
            self.selected_language.set(lang)
            self.lang_button.itemconfig(self.lang_text_id, text=lang)

        # Function: create custom dropdown styled like your buttons
        def create_language_dropdown(parent, x, y, w=200, h=45):

            c = tk.Canvas(parent, width=w, height=h, bg="#3b4cca", highlightthickness=0)

            # Draw rounded orange button background
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            draw.rectangle((0, 0, w, h), fill="#3b4cca")   #3b4cca

            # Glow highlight
            glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            g = ImageDraw.Draw(glow)
           
            g.rectangle((2, 2, w-2, h-2), fill=(255, 255, 255, 28))

            img = Image.alpha_composite(img, glow)

            tk_img = ImageTk.PhotoImage(img)
            c._img = tk_img
            c.create_image(0, 0, image=tk_img, anchor="nw")

            # Placeholder text inside button
            self.lang_text_id = c.create_text(
                w // 2, h // 2,
                text=self.selected_language.get(),
                fill="white",
                font=("Times New Roman", 16, "bold")
            )

            # On click → show dropdown
            def open_menu(event):
                menu = tk.Menu(self.root, tearoff=0,
                            bg="#1C1C1C",
                            fg="white",
                            activebackground="#f39c12",
                            activeforeground="black",
                            font=("Times New Roman", 14),
                            borderwidth=2)

                for lang in self.language_map.keys():
                    menu.add_command(label=lang, command=lambda l=lang: set_language(l))

                menu.post(c.winfo_rootx(), c.winfo_rooty() + h)

            c.bind("<Button-1>", open_menu)
            c.place(x=x, y=y)

            return c

        # Create the dropdown box
        self.lang_button = create_language_dropdown(self.root, 640, 740)
        
        


        # Speak translated text
        self.speak_trans_btn = tk.Button(
            self.root, text="Speak Translation 🔊", bg="#2E86C1",
            activebackground="#1F618D", fg="white",
            font=("Times New Roman", 16, "bold"), bd=0, relief="flat",
            command=self.speak_translation
        )
        # self.speak_trans_btn.place(x=1300, y=740, width=200, height=45)
        self.speak_trans_btn.place(x=1080, y=740, width=200, height=45)

        # Label to show translation
        self.translation_output = tk.Label(
            self.root, text="", font=("Times New Roman", 16,"bold"),
            fg="#00FFAA", bg="#1C1C1C", wraplength=500, justify="left"
        )
        self.translation_output.place(x=880, y=560)


        self.clear_translation_btn = tk.Button(
            self.root, text="Clear Translation", bg="#2E86C1",
            activebackground="#641E16", fg="white",
            font=("Times New Roman", 16, "bold"), bd=0, relief="flat",
            command=self.clear_translated_text
        )
        # self.clear_translation_btn.place(x=1080, y=740, width=200, height=45)
        self.clear_translation_btn.place(x=1300, y=740, width=200, height=45)

       


        self.str = ""
        self.ccc=0
        self.word = " "
        self.current_symbol = "C"
        self.photo = "Empty"
         
       
        

        self.word1=" "
        self.word2 = " "
        self.word3 = " "
        self.word4 = " "

        self.video_loop()

        self.recording = False
        self.recognizer = sr.Recognizer()


        



    def video_loop(self):
        try:
            ok, frame = self.vs.read()
            cv2image = cv2.flip(frame, 1)
         
            if cv2image is not None and cv2image.size > 0:
                hands = hd.findHands(cv2image, draw=False, flipType=True)
                cv2image_copy=np.array(cv2image)
                cv2image = cv2.cvtColor(cv2image, cv2.COLOR_BGR2RGB)
                self.current_image = Image.fromarray(cv2image)
                imgtk = ImageTk.PhotoImage(image=self.current_image)
                self.panel.imgtk = imgtk
                self.panel.config(image=imgtk)


                if hands and len(hands) > 0:

                    hand = hands[0]

                    if hands and len(hands) > 0:
                        hand = hands[0]

                        if isinstance(hand, dict) and 'bbox' in hand:
                            map = hand
                        else:
                            return

                        x, y, w, h = map['bbox']
                        image = cv2image_copy[y-offset:y+h+offset, x-offset:x+w+offset]
                    else:
                        return



                    x, y, w, h = map['bbox']
                    image = cv2image_copy[y - offset:y + h + offset, x - offset:x + w + offset]

                    white = cv2.imread("white.jpg")

                    
                    if image is not None and image.size > 0:
                        handz = hd2.findHands(image, draw=False, flipType=True)
                        self.ccc += 1
                        if handz[0]:
                            hand = handz[0]
                            handmap=hand[0]
                            self.pts = handmap['lmList']
                            

                            os = ((400 - w) // 2) - 15
                            os1 = ((400 - h) // 2) - 15
                            for t in range(0, 4, 1):
                                cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                         (0, 255, 0), 3)
                            for t in range(5, 8, 1):
                                cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                         (0, 255, 0), 3)
                            for t in range(9, 12, 1):
                                cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                         (0, 255, 0), 3)
                            for t in range(13, 16, 1):
                                cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                         (0, 255, 0), 3)
                            for t in range(17, 20, 1):
                                cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                         (0, 255, 0), 3)
                            cv2.line(white, (self.pts[5][0] + os, self.pts[5][1] + os1), (self.pts[9][0] + os, self.pts[9][1] + os1), (0, 255, 0),
                                     3)
                            cv2.line(white, (self.pts[9][0] + os, self.pts[9][1] + os1), (self.pts[13][0] + os, self.pts[13][1] + os1), (0, 255, 0),
                                     3)
                            cv2.line(white, (self.pts[13][0] + os, self.pts[13][1] + os1), (self.pts[17][0] + os, self.pts[17][1] + os1),
                                     (0, 255, 0), 3)
                            cv2.line(white, (self.pts[0][0] + os, self.pts[0][1] + os1), (self.pts[5][0] + os, self.pts[5][1] + os1), (0, 255, 0),
                                     3)
                            cv2.line(white, (self.pts[0][0] + os, self.pts[0][1] + os1), (self.pts[17][0] + os, self.pts[17][1] + os1), (0, 255, 0),
                                     3)

                            for i in range(21):
                                cv2.circle(white, (self.pts[i][0] + os, self.pts[i][1] + os1), 2, (0, 0, 255), 1)

                          
                            res = white

                            if self.ccc % 2 == 0:
                                self.predict(res)


                            self.current_image2 = Image.fromarray(res)

                            imgtk = ImageTk.PhotoImage(image=self.current_image2)

                            self.panel2.imgtk = imgtk
                            self.panel2.config(image=imgtk)

                            self.panel3.config(text=self.current_symbol, font=("Times New Roman", 20))

                            self.b1.config(text=self.word1, font=("Times New Roman", 18), wraplength=825, command=self.action1)
                            self.b2.config(text=self.word2, font=("Times New Roman", 18), wraplength=825,  command=self.action2)
                            self.b3.config(text=self.word3, font=("Times New Roman", 18), wraplength=825,  command=self.action3)
                            self.b4.config(text=self.word4, font=("Times New Roman", 18), wraplength=825,  command=self.action4)

                self.panel5.config(text=self.str, font=("Times New Roman", 20), wraplength=1025)
    
        except Exception :
           
            print("==", traceback.format_exc())
            pass

            if hands:
            
                hand = hands[0]
                x, y, w, h = hand['bbox']
                image = cv2image_copy[y - offset:y + h + offset, x - offset:x + w + offset]

                white = cv2.imread("white.jpg")
              

                handz = hd2.findHands(image, draw=False, flipType=True)
                print(" ", self.ccc)
                self.ccc += 1
                if handz:
                    hand = handz[0]
                    self.pts = hand['lmList']
                   

                    os = ((400 - w) // 2) - 15
                    os1 = ((400 - h) // 2) - 15
                    for t in range(0, 4, 1):
                        cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                 (0, 255, 0), 3)
                    for t in range(5, 8, 1):
                        cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                 (0, 255, 0), 3)
                    for t in range(9, 12, 1):
                        cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                 (0, 255, 0), 3)
                    for t in range(13, 16, 1):
                        cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                 (0, 255, 0), 3)
                    for t in range(17, 20, 1):
                        cv2.line(white, (self.pts[t][0] + os, self.pts[t][1] + os1), (self.pts[t + 1][0] + os, self.pts[t + 1][1] + os1),
                                 (0, 255, 0), 3)
                    cv2.line(white, (self.pts[5][0] + os, self.pts[5][1] + os1), (self.pts[9][0] + os, self.pts[9][1] + os1), (0, 255, 0),
                             3)
                    cv2.line(white, (self.pts[9][0] + os, self.pts[9][1] + os1), (self.pts[13][0] + os, self.pts[13][1] + os1), (0, 255, 0),
                             3)
                    cv2.line(white, (self.pts[13][0] + os, self.pts[13][1] + os1), (self.pts[17][0] + os, self.pts[17][1] + os1),
                             (0, 255, 0), 3)
                    cv2.line(white, (self.pts[0][0] + os, self.pts[0][1] + os1), (self.pts[5][0] + os, self.pts[5][1] + os1), (0, 255, 0),
                             3)
                    cv2.line(white, (self.pts[0][0] + os, self.pts[0][1] + os1), (self.pts[17][0] + os, self.pts[17][1] + os1), (0, 255, 0),
                             3)

                    for i in range(21):
                        cv2.circle(white, (self.pts[i][0] + os, self.pts[i][1] + os1), 2, (0, 0, 255), 1)

                    res=white
                    self.predict(res)

                    self.current_image2 = Image.fromarray(res)

                    imgtk = ImageTk.PhotoImage(image=self.current_image2)

                    self.panel2.imgtk = imgtk
                    self.panel2.config(image=imgtk)

                    self.panel3.config(text=self.current_symbol, font=("Times New Roman", 20))

                   
                    self.b1.config(text=self.word1, font=("Times New Roman", 18), wraplength=825, command=self.action1)
                    self.b2.config(text=self.word2, font=("Times New Roman", 18), wraplength=825,  command=self.action2)
                    self.b3.config(text=self.word3, font=("Times New Roman", 18), wraplength=825,  command=self.action3)
                    self.b4.config(text=self.word4, font=("Times New Roman", 18), wraplength=825,  command=self.action4)

            self.panel5.config(text=self.str, font=("Times New Roman", 20), wraplength=1025)
        except Exception:
            print("==", traceback.format_exc())
        finally:
           
            self.root.after(1, self.video_loop) 


    def distance(self,x,y):
        return math.sqrt(((x[0] - y[0]) ** 2) + ((x[1] - y[1]) ** 2))
    


    def toggle_recording(self):
        if not self.recording:
            self.recording = True
            self.voice_btn.config(text="Stop Recording ⛔", bg="#C0392B")
            threading.Thread(target=self.voice_record_loop, daemon=True).start()
        else:
            self.recording = False
            self.voice_btn.config(text="Start Recording 🎤", bg="#28A745")


    def voice_record_loop(self):
        recognizer = self.recognizer
        mic = sr.Microphone()


        with mic as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            print("Ready to listen...")

            while self.recording:
                try:
                    print("Listening...")
                    # audio = recognizer.listen(source, timeout=3, phrase_time_limit=3)
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=6)

                    print("Recognizing...")

                    text = recognizer.recognize_google(audio)
                    print("Heard:", text)

                    self.str += " " + text.upper()

                    self.panel5.config(
                        text=self.str, 
                        font=("Times New Roman", 20), 
                        wraplength=1025
                    )

                except sr.WaitTimeoutError:
                    continue
                except Exception as e:
                    print("Voice error:", e)


   

    def apply_suggestion(self, suggestion):

        if not suggestion.strip():
            return

        suggestion = suggestion.upper()  

        current = (self.str or "").strip()
        words = current.split()

     
        if getattr(self, "suggestion_source", "") == "context":

            if len(words) == 1:
               
                main_word = words[0]
                self.str = f"{main_word} {suggestion}"

            else:
             
                main_word = words[0]
                self.str = f"{main_word} {suggestion}"

        else:
           
            if words:
                words[-1] = suggestion
                self.str = " ".join(words)
            else:
                self.str = suggestion

        self.panel5.config(text=self.str, font=("Times New Roman", 20), wraplength=1025)




 
    def action1(self):
        self.apply_suggestion(self.word1)

    def action2(self):
        self.apply_suggestion(self.word2)

    def action3(self):
        self.apply_suggestion(self.word3)

    def action4(self):
        self.apply_suggestion(self.word4)


   
    def speak_fun(self):
        try:
            threading.Thread(target=self._speak_background).start()
        except Exception as e:
            print("Speech error:", e)

    def _speak_background(self):
        self.speak_engine.stop()
        self.speak_engine.say(self.str)
        self.speak_engine.runAndWait()



    def clear_fun(self):
        self.str=" "
        self.word1 = " "
        self.word2 = " "
        self.word3 = " "
        self.word4 = " "

    


    def predict(self, test_image):
        white=test_image
        white = white.reshape(1, 400, 400, 3)
        prob = np.array(self.model.predict(white)[0], dtype='float32')
        ch1 = np.argmax(prob, axis=0)
        prob[ch1] = 0
        ch2 = np.argmax(prob, axis=0)
        prob[ch2] = 0
        ch3 = np.argmax(prob, axis=0)
        prob[ch3] = 0

        pl = [ch1, ch2]

        # condition for [Aemnst]
        l = [[5, 2], [5, 3], [3, 5], [3, 6], [3, 0], [3, 2], [6, 4], [6, 1], [6, 2], [6, 6], [6, 7], [6, 0], [6, 5],
             [4, 1], [1, 0], [1, 1], [6, 3], [1, 6], [5, 6], [5, 1], [4, 5], [1, 4], [1, 5], [2, 0], [2, 6], [4, 6],
             [1, 0], [5, 7], [1, 6], [6, 1], [7, 6], [2, 5], [7, 1], [5, 4], [7, 0], [7, 5], [7, 2]]
        if pl in l:
            if (self.pts[6][1] < self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] < self.pts[20][
                1]):
                ch1 = 0

        # condition for [o][s]
        l = [[2, 2], [2, 1]]
        if pl in l:
            if (self.pts[5][0] < self.pts[4][0]):
                ch1 = 0
                print("++++++++++++++++++")
                # print("00000")

        # condition for [c0][aemnst]
        l = [[0, 0], [0, 6], [0, 2], [0, 5], [0, 1], [0, 7], [5, 2], [7, 6], [7, 1]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[0][0] > self.pts[8][0] and self.pts[0][0] > self.pts[4][0] and self.pts[0][0] > self.pts[12][0] and self.pts[0][0] > self.pts[16][
                0] and self.pts[0][0] > self.pts[20][0]) and self.pts[5][0] > self.pts[4][0]:
                ch1 = 2

        # condition for [c0][aemnst]
        l = [[6, 0], [6, 6], [6, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if self.distance(self.pts[8], self.pts[16]) < 52:
                ch1 = 2


        # condition for [gh][bdfikruvw]
        l = [[1, 4], [1, 5], [1, 6], [1, 3], [1, 0]]
        pl = [ch1, ch2]

        if pl in l:
            if self.pts[6][1] > self.pts[8][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] < self.pts[20][1] and self.pts[0][0] < self.pts[8][
                0] and self.pts[0][0] < self.pts[12][0] and self.pts[0][0] < self.pts[16][0] and self.pts[0][0] < self.pts[20][0]:
                ch1 = 3



        # con for [gh][l]
        l = [[4, 6], [4, 1], [4, 5], [4, 3], [4, 7]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[4][0] > self.pts[0][0]:
                ch1 = 3

        # con for [gh][pqz]
        l = [[5, 3], [5, 0], [5, 7], [5, 4], [5, 2], [5, 1], [5, 5]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[2][1] + 15 < self.pts[16][1]:
                ch1 = 3

        # con for [l][x]
        l = [[6, 4], [6, 1], [6, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if self.distance(self.pts[4], self.pts[11]) > 55:
                ch1 = 4

        # con for [l][d]
        l = [[1, 4], [1, 6], [1, 1]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.distance(self.pts[4], self.pts[11]) > 50) and (
                    self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] <
                    self.pts[20][1]):
                ch1 = 4

        # con for [l][gh]
        l = [[3, 6], [3, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[4][0] < self.pts[0][0]):
                ch1 = 4

        # con for [l][c0]
        l = [[2, 2], [2, 5], [2, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[1][0] < self.pts[12][0]):
                ch1 = 4

        # con for [l][c0]
        l = [[2, 2], [2, 5], [2, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[1][0] < self.pts[12][0]):
                ch1 = 4

        # con for [gh][z]
        l = [[3, 6], [3, 5], [3, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] < self.pts[20][
                1]) and self.pts[4][1] > self.pts[10][1]:
                ch1 = 5

        # con for [gh][pq]
        l = [[3, 2], [3, 1], [3, 6]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[4][1] + 17 > self.pts[8][1] and self.pts[4][1] + 17 > self.pts[12][1] and self.pts[4][1] + 17 > self.pts[16][1] and self.pts[4][
                1] + 17 > self.pts[20][1]:
                ch1 = 5

        # con for [l][pqz]
        l = [[4, 4], [4, 5], [4, 2], [7, 5], [7, 6], [7, 0]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[4][0] > self.pts[0][0]:
                ch1 = 5

        # con for [pqz][aemnst]
        l = [[0, 2], [0, 6], [0, 1], [0, 5], [0, 0], [0, 7], [0, 4], [0, 3], [2, 7]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[0][0] < self.pts[8][0] and self.pts[0][0] < self.pts[12][0] and self.pts[0][0] < self.pts[16][0] and self.pts[0][0] < self.pts[20][0]:
                ch1 = 5

        # con for [pqz][yj]
        l = [[5, 7], [5, 2], [5, 6]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[3][0] < self.pts[0][0]:
                ch1 = 7

        # con for [l][yj]
        l = [[4, 6], [4, 2], [4, 4], [4, 1], [4, 5], [4, 7]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[6][1] < self.pts[8][1]:
                ch1 = 7

        # con for [x][yj]
        l = [[6, 7], [0, 7], [0, 1], [0, 0], [6, 4], [6, 6], [6, 5], [6, 1]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[18][1] > self.pts[20][1]:
                ch1 = 7

        # condition for [x][aemnst]
        l = [[0, 4], [0, 2], [0, 3], [0, 1], [0, 6]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[5][0] > self.pts[16][0]:
                ch1 = 6


        # condition for [yj][x]
        print("2222  ch1=+++++++++++++++++", ch1, ",", ch2)
        l = [[7, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[18][1] < self.pts[20][1] and self.pts[8][1] < self.pts[10][1]:
                ch1 = 6

        # condition for [c0][x]
        l = [[2, 1], [2, 2], [2, 6], [2, 7], [2, 0]]
        pl = [ch1, ch2]
        if pl in l:
            if self.distance(self.pts[8], self.pts[16]) > 50:
                ch1 = 6

        # con for [l][x]

        l = [[4, 6], [4, 2], [4, 1], [4, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if self.distance(self.pts[4], self.pts[11]) < 60:
                ch1 = 6

        # con for [x][d]
        l = [[1, 4], [1, 6], [1, 0], [1, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[5][0] - self.pts[4][0] - 15 > 0:
                ch1 = 6

        # con for [b][pqz]
        l = [[5, 0], [5, 1], [5, 4], [5, 5], [5, 6], [6, 1], [7, 6], [0, 2], [7, 1], [7, 4], [6, 6], [7, 2], [5, 0],
             [6, 3], [6, 4], [7, 5], [7, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and self.pts[18][1] > self.pts[20][
                1]):
                ch1 = 1

        # con for [f][pqz]
        l = [[6, 1], [6, 0], [0, 3], [6, 4], [2, 2], [0, 6], [6, 2], [7, 6], [4, 6], [4, 1], [4, 2], [0, 2], [7, 1],
             [7, 4], [6, 6], [7, 2], [7, 5], [7, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[6][1] < self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and
                    self.pts[18][1] > self.pts[20][1]):
                ch1 = 1

        l = [[6, 1], [6, 0], [4, 2], [4, 1], [4, 6], [4, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and
                    self.pts[18][1] > self.pts[20][1]):
                ch1 = 1

        # con for [d][pqz]
        fg = 19
        # print("_________________ch1=",ch1," ch2=",ch2)
        l = [[5, 0], [3, 4], [3, 0], [3, 1], [3, 5], [5, 5], [5, 4], [5, 1], [7, 6]]
        pl = [ch1, ch2]
        if pl in l:
            if ((self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and
                 self.pts[18][1] < self.pts[20][1]) and (self.pts[2][0] < self.pts[0][0]) and self.pts[4][1] > self.pts[14][1]):
                ch1 = 1

        l = [[4, 1], [4, 2], [4, 4]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.distance(self.pts[4], self.pts[11]) < 50) and (
                    self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] <
                    self.pts[20][1]):
                ch1 = 1

        l = [[3, 4], [3, 0], [3, 1], [3, 5], [3, 6]]
        pl = [ch1, ch2]
        if pl in l:
            if ((self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and
                 self.pts[18][1] < self.pts[20][1]) and (self.pts[2][0] < self.pts[0][0]) and self.pts[14][1] < self.pts[4][1]):
                ch1 = 1

        l = [[6, 6], [6, 4], [6, 1], [6, 2]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[5][0] - self.pts[4][0] - 15 < 0:
                ch1 = 1

        # con for [i][pqz]
        l = [[5, 4], [5, 5], [5, 1], [0, 3], [0, 7], [5, 0], [0, 2], [6, 2], [7, 5], [7, 1], [7, 6], [7, 7]]
        pl = [ch1, ch2]
        if pl in l:
            if ((self.pts[6][1] < self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and
                 self.pts[18][1] > self.pts[20][1])):
                ch1 = 1

        # con for [yj][bfdi]
        l = [[1, 5], [1, 7], [1, 1], [1, 6], [1, 3], [1, 0]]
        pl = [ch1, ch2]
        if pl in l:
            if (self.pts[4][0] < self.pts[5][0] + 15) and (
            (self.pts[6][1] < self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and
             self.pts[18][1] > self.pts[20][1])):
                ch1 = 7

        # con for [uvr]
        l = [[5, 5], [5, 0], [5, 4], [5, 1], [4, 6], [4, 1], [7, 6], [3, 0], [3, 5]]
        pl = [ch1, ch2]
        if pl in l:
            if ((self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and
                 self.pts[18][1] < self.pts[20][1])) and self.pts[4][1] > self.pts[14][1]:
                ch1 = 1

        # con for [w]
        fg = 13
        l = [[3, 5], [3, 0], [3, 6], [5, 1], [4, 1], [2, 0], [5, 0], [5, 5]]
        pl = [ch1, ch2]
        if pl in l:
            if not (self.pts[0][0] + fg < self.pts[8][0] and self.pts[0][0] + fg < self.pts[12][0] and self.pts[0][0] + fg < self.pts[16][0] and
                    self.pts[0][0] + fg < self.pts[20][0]) and not (
                    self.pts[0][0] > self.pts[8][0] and self.pts[0][0] > self.pts[12][0] and self.pts[0][0] > self.pts[16][0] and self.pts[0][0] > self.pts[20][
                0]) and self.distance(self.pts[4], self.pts[11]) < 50:
                ch1 = 1

        # con for [w]

        l = [[5, 0], [5, 5], [0, 1]]
        pl = [ch1, ch2]
        if pl in l:
            if self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1]:
                ch1 = 1

       
        if ch1 == 0:
            ch1 = 'S'
            if self.pts[4][0] < self.pts[6][0] and self.pts[4][0] < self.pts[10][0] and self.pts[4][0] < self.pts[14][0] and self.pts[4][0] < self.pts[18][0]:
                ch1 = 'A'
            if self.pts[4][0] > self.pts[6][0] and self.pts[4][0] < self.pts[10][0] and self.pts[4][0] < self.pts[14][0] and self.pts[4][0] < self.pts[18][
                0] and self.pts[4][1] < self.pts[14][1] and self.pts[4][1] < self.pts[18][1]:
                ch1 = 'T'
            if self.pts[4][1] > self.pts[8][1] and self.pts[4][1] > self.pts[12][1] and self.pts[4][1] > self.pts[16][1] and self.pts[4][1] > self.pts[20][1]:
                ch1 = 'E'
            if self.pts[4][0] > self.pts[6][0] and self.pts[4][0] > self.pts[10][0] and self.pts[4][0] > self.pts[14][0] and self.pts[4][1] < self.pts[18][1]:
                ch1 = 'M'
            if self.pts[4][0] > self.pts[6][0] and self.pts[4][0] > self.pts[10][0] and self.pts[4][1] < self.pts[18][1] and self.pts[4][1] < self.pts[14][1]:
                ch1 = 'N' 

        if ch1 == 2:
            if self.distance(self.pts[12], self.pts[4]) > 42:
                ch1 = 'C'
                
            else:
                ch1 = 'O'

        if ch1 == 3:
            if (self.distance(self.pts[8], self.pts[12])) > 72:
                ch1 = 'G'
            else:
                ch1 = 'H'

        if ch1 == 7:
            if self.distance(self.pts[8], self.pts[4]) > 42:
                ch1 = 'Y'
            else:
                ch1 = 'J'

        if ch1 == 4:
            ch1 = 'L'

        if ch1 == 6:
            ch1 = 'X'

        if ch1 == 5:
            if self.pts[4][0] > self.pts[12][0] and self.pts[4][0] > self.pts[16][0] and self.pts[4][0] > self.pts[20][0]:
                if self.pts[8][1] < self.pts[5][1]:
                    ch1 = 'Z'
                else:
                    ch1 = 'Q'
            else:
                ch1 = 'P'

        if ch1 == 1:
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and self.pts[18][1] > self.pts[20][
                1]):
                ch1 = 'B'
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] < self.pts[20][
                1]):
                ch1 = 'D'
            if (self.pts[6][1] < self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and self.pts[18][1] > self.pts[20][
                1]):
                ch1 = 'F'
            if (self.pts[6][1] < self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] > self.pts[20][
                1]):
                ch1 = 'I'
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and self.pts[18][1] < self.pts[20][
                1]):
                ch1 = 'W'
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] < self.pts[20][
                1]) and self.pts[4][1] < self.pts[9][1]:
                ch1 = 'K'
            if ((self.distance(self.pts[8], self.pts[12]) - self.distance(self.pts[6], self.pts[10])) < 8) and (
                    self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] <
                    self.pts[20][1]):
                ch1 = 'U'
            if ((self.distance(self.pts[8], self.pts[12]) - self.distance(self.pts[6], self.pts[10])) >= 8) and (
                    self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] <
                    self.pts[20][1]) and (self.pts[4][1] > self.pts[9][1]):
                ch1 = 'V'

            if (self.pts[8][0] > self.pts[12][0]) and (
                    self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] <
                    self.pts[20][1]):
                ch1 = 'R'

        if ch1 == 1 or ch1 =='E' or ch1 =='S' or ch1 =='X' or ch1 =='Y' or ch1 =='B':
            if (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] < self.pts[12][1] and self.pts[14][1] < self.pts[16][1] and self.pts[18][1] > self.pts[20][1]):
                ch1=" "



        print(self.pts[4][0] < self.pts[5][0])
        if ch1 == 'E' or ch1=='Y' or ch1=='B':
            if (self.pts[4][0] < self.pts[5][0]) and (self.pts[6][1] > self.pts[8][1] and self.pts[10][1] > self.pts[12][1] and self.pts[14][1] > self.pts[16][1] and self.pts[18][1] > self.pts[20][1]):
                ch1="Next"


        if ch1 == 'Next' or 'B' or 'C' or 'H' or 'F' or 'X':
            if (self.pts[0][0] > self.pts[8][0] and self.pts[0][0] > self.pts[12][0] and self.pts[0][0] > self.pts[16][0] and self.pts[0][0] > self.pts[20][0]) and (self.pts[4][1] < self.pts[8][1] and self.pts[4][1] < self.pts[12][1] and self.pts[4][1] < self.pts[16][1] and self.pts[4][1] < self.pts[20][1]) and (self.pts[4][1] < self.pts[6][1] and self.pts[4][1] < self.pts[10][1] and self.pts[4][1] < self.pts[14][1] and self.pts[4][1] < self.pts[18][1]):
                ch1 = 'Backspace'


        if ch1=="Next" and self.prev_char!="Next":
            if self.ten_prev_char[(self.count-2)%10]!="Next":
                if self.ten_prev_char[(self.count-2)%10]=="Backspace":
                    self.str=self.str[0:-1]
                else:
                    if self.ten_prev_char[(self.count - 2) % 10] != "Backspace":
                        self.str = self.str + self.ten_prev_char[(self.count-2)%10]
            else:
                if self.ten_prev_char[(self.count - 0) % 10] != "Backspace":
                    self.str = self.str + self.ten_prev_char[(self.count - 0) % 10]


        if ch1=="  " and self.prev_char!="  ":
            self.str = self.str + "  "

        self.prev_char=ch1
        self.current_symbol=ch1
        self.count += 1
        self.ten_prev_char[self.count%10]=ch1


      
        if len(self.str.strip()) != 0:
            st = self.str.rfind(" ")
            ed = len(self.str)
            word = self.str[st + 1:ed]
            self.word = word

            if len(word.strip()) != 0:
                # suggestions, source_type = get_hybrid_suggestions(word, self.context_suggestions, self.spell_checker)
                suggestions, source_type = get_hybrid_suggestions(
                    word, 
                    self.context_suggestions, 
                    self.word_dict, 
                    self.spell_checker
                )

                # self.word1, self.word2, self.word3, self.word4 = suggestions
                self.word1 = suggestions[0] if len(suggestions) > 0 else " "
                self.word2 = suggestions[1] if len(suggestions) > 1 else " "
                self.word3 = suggestions[2] if len(suggestions) > 2 else " "
                self.word4 = suggestions[3] if len(suggestions) > 3 else " "

                self.suggestion_source = source_type  # store the type

            else:
                self.word1 = self.word2 = self.word3 = self.word4 = " "
        else:
            self.word1 = self.word2 = self.word3 = self.word4 = " "

        
    def voice_to_text(self):
        """Start voice recognition in a separate thread to avoid UI freeze."""
        threading.Thread(target=self._listen_microphone, daemon=True).start()

    def _listen_microphone(self):
        """Handles microphone input and updates the sentence text."""
        try:
            recognizer = sr.Recognizer()

            # Use correct microphone index
            # with sr.Microphone(device_index=1) as source:
            with sr.Microphone() as source:

                print("Listening...")
                recognizer.adjust_for_ambient_noise(source, duration=1)
                audio = recognizer.listen(source, phrase_time_limit=5)
                print("Recognizing...")

            # Convert voice → text
            text = recognizer.recognize_google(audio)
            print("You said:", text)

            # Update your main ASL text
            self.str += " " + text.upper()

            # Update the label on UI
            self.panel5.config(
                text=self.str,
                font=("Times New Roman", 20),
                wraplength=1025
            )

        except sr.UnknownValueError:
            print("Could not understand the audio")
        except sr.RequestError:
            print("API unavailable / no internet")
        except Exception as e:
            print("Voice error:", e)

    def clear_translated_text(self):
        # Clear only the translated output
        self.translation_output.config(text="")
        self.last_translated_text = ""


   
    def translate_text(self):
        """Start translation in a background thread (prevents UI freezing)"""
        threading.Thread(target=self._translate_background, daemon=True).start()


    def _translate_background(self):
        """
        Background translation with retries and UI update.
        Runs in a daemon thread started by translate_text().
        """
        try:
            text_to_translate = self.str.strip()
            if not text_to_translate:
                self.translation_output.after(0, lambda: self.translation_output.config(text="(No text to translate)"))
                return

            lang_name = self.selected_language.get()
            if lang_name == "Translate To ▼":
                self.translation_output.after(0, lambda: self.translation_output.config(text="(Please select a language)"))
                return

            target_lang = self.language_map[lang_name]

            # show immediate feedback
            self.translation_output.after(0, lambda: self.translation_output.config(text="Translating..."))

            # Try multiple attempts (small retry with short delay)
            result = None
            attempts = 3
            for attempt in range(attempts):
                try:
                    translated = self.translator.translate(text_to_translate, dest=target_lang)
                    result = translated.text
                    break
                except Exception as e:
                    print(f"Translate attempt {attempt+1} failed: {e}")
                    # small backoff before next attempt
                    time.sleep(1)

            if result is None:
                result = "(Translation Failed — check internet / try again)"

            # Save for TTS
            self.last_translated_text = result

            # Update UI safely
            self.translation_output.after(0, lambda: self.translation_output.config(text=result))

        except Exception as e:
            print("Translation error (outer):", e)
            self.translation_output.after(0, lambda: self.translation_output.config(text="Translation Failed"))




    def speak_translation(self):
        threading.Thread(target=self._speak_translation_background, daemon=True).start()

    def _speak_translation_background(self):
        try:
            if not hasattr(self, "last_translated_text"):
                print("Nothing to speak")
                return

            lang_name = self.selected_language.get()
            lang_code = self.language_map[lang_name]

            text = self.last_translated_text

            tts = gTTS(text=text, lang=lang_code)

            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as fp:
                temp_path = fp.name

            tts.save(temp_path)
            playsound(temp_path)
            os.remove(temp_path)

        except Exception as e:
            print("TTS Error:", e)



        
    def destructor(self):
            print(self.ten_prev_char)
            self.root.destroy()
            self.vs.release()
            cv2.destroyAllWindows()


print("Starting Application...")

(Application()).root.mainloop()



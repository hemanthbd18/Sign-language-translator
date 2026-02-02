import pkg_resources

required_packages = [
    "numpy",
    "opencv-python",
    "cvzone",
    "tensorflow",
    "keras",
    "pillow",
    "enchant",
    "pyttsx3",
    "speechrecognition",
    "googletrans",
    "gtts",
    "playsound"
]

print("\n===== PROJECT LIBRARY VERSIONS =====\n")

for pkg in required_packages:
    try:
        version = pkg_resources.get_distribution(pkg).version
        print(f"{pkg:<20} : {version}")
    except Exception:
        print(f"{pkg:<20} : NOT INSTALLED")

print("\n====================================\n")

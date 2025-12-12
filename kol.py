import turtle
import pyttsx3
import time

# ================= TTS SETUP =================
engine = pyttsx3.init()
engine.setProperty('rate', 150)
engine.setProperty('voice', 'english')

enable_speak = False  # Global flag

def speak(text):
    """Speak immediately if enabled"""
    if enable_speak:
        engine.say(text)
        engine.runAndWait()  # Run immediately to avoid queuing

# ================= USER INPUT =================
def get_user_input():
    global enable_speak

    print("=== SIKKU KOLAM GENERATOR ===")
    print("Traditional looping curves around dots\n")

    while True:
        try:
            rows = int(input("Enter number of rows (3-15): "))
            if 3 <= rows <= 15:
                break
        except:
            pass
        print("Enter 3 to 15")

    while True:
        try:
            cols = int(input("Enter number of columns (3-15): "))
            if 3 <= cols <= 15:
                break
        except:
            pass
        print("Enter 3 to 15")

    while True:
        animate = input("Show drawing animation? (y/n): ").lower()
        if animate in ['y', 'n']:
            break

    while True:
        voice = input("Enable voice instructions? (y/n): ").lower()
        if voice in ['y', 'n']:
            enable_speak = (voice == 'y')
            break

    return rows, cols, animate

# ================= TURTLE SETUP =================
def setup_turtle(animate):
    turtle.reset()
    turtle.pensize(3)
    turtle.hideturtle()
    turtle.bgcolor("white")
    if animate == 'n':
        turtle.tracer(0, 0)
    else:
        turtle.speed(1)
        turtle.delay(20)

# ================= DOT GRID =================
def draw_dots(rows, cols, spacing):
    dot_positions = []
    start_x = -(cols * spacing) / 2 + spacing / 2
    start_y = (rows * spacing) / 2 - spacing / 2
    for i in range(rows):
        row = []
        for j in range(cols):
            x = start_x + j * spacing
            y = start_y - i * spacing
            turtle.penup()
            turtle.goto(x, y)
            turtle.dot(8, "red")
            row.append((x, y))
        dot_positions.append(row)
    return dot_positions

# ================= BEZIER CURVE =================
def bezier(x1, y1, x2, y2, cx, cy):
    turtle.penup()
    turtle.goto(x1, y1)
    turtle.pendown()
    steps = 100
    for t in range(steps + 1):
        tt = t / steps
        x = (1-tt)**2 * x1 + 2*(1-tt)*tt*cx + tt**2 * x2
        y = (1-tt)**2 * y1 + 2*(1-tt)*tt*cy + tt**2 * y2
        turtle.goto(x, y)

# ================= PRINT DIRECTION =================
def print_direction(label, a1, a2, b1, b2):
    print(f"\n{label}:")
    speak(label)
    if a2 > a1:
        print("→ Right")
        speak("path is on Right")
    elif a2 < a1:
        print("← Left")
        speak("path is on Left")
    if b2 > b1:
        print("↑ Up")
        speak("path is on Up")
    elif b2 < b1:
        print("↓ Down")
        speak("path is on Down")

# ================= SIKKU LOOP GENERATOR =================
def generate_sikku(dot_positions, rows, cols, spacing):
    offset = spacing / 2.5
    turtle.color("black")
    for i in range(rows-1):
        for j in range(cols-1):

            print("\n==============================")
            print("=== New Loop Created ===")
            print("==============================")
            print("Loop Start\n")

            speak("New Loop Created. Loop Start.")

            # Define the four corner points
            p1 = dot_positions[i][j]
            p2 = dot_positions[i][j+1]
            p3 = dot_positions[i+1][j+1]
            p4 = dot_positions[i+1][j]

            # Midpoints for Bezier control
            m12 = ((p1[0]+p2[0])/2, p1[1])
            m23 = (p2[0], (p2[1]+p3[1])/2)
            m34 = ((p3[0]+p4[0])/2, p3[1])
            m41 = (p4[0], (p4[1]+p1[1])/2)

            # Draw four segments with TTS directions
            print_direction("Segment 1", m12[0], m23[0], m12[1], m23[1])
            bezier(m12[0], m12[1], m23[0], m23[1], p2[0]+offset, p2[1]+offset)

            print_direction("Segment 2", m23[0], m34[0], m23[1], m34[1])
            bezier(m23[0], m23[1], m34[0], m34[1], p3[0]+offset, p3[1]-offset)

            print_direction("Segment 3", m34[0], m41[0], m34[1], m41[1])
            bezier(m34[0], m34[1], m41[0], m41[1], p4[0]-offset, p4[1]-offset)

            print_direction("Segment 4", m41[0], m12[0], m41[1], m12[1])
            bezier(m41[0], m41[1], m12[0], m12[1], p1[0]-offset, p1[1]+offset)

            print("\n=== Loop Closed ===\n")
            speak("Loop Closed")

# ================= MAIN =================
def main():
    rows, cols, animate = get_user_input()
    spacing = 50

    setup_turtle(animate)
    dots = draw_dots(rows, cols, spacing)

    print("\nDrawing sikku weaving loops...\n")
    generate_sikku(dots, rows, cols, spacing)

    if animate == 'n':
        turtle.update()

    print("\nDone")
    speak("Done")
    turtle.done()

if __name__ == "__main__":
    main()

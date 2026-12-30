"""A text field that writes what is in it to the file named by its argument."""
import sys, tkinter

root = tkinter.Tk()
root.title("Test field")
root.geometry("900x420+40+40")
field = tkinter.Text(root, font=("DejaVu Sans", 13), wrap="word")
field.pack(fill="both", expand=True)
field.focus_force()

def keep():
    with open(sys.argv[1], "w", encoding="utf-8") as file:
        file.write(field.get("1.0", "end-1c"))
    root.after(200, keep)

keep()
root.mainloop()

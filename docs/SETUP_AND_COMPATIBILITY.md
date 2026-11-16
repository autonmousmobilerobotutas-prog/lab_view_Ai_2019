# Local LabVIEW 2019 setup and proof plan

## Preflight checklist

1. Record Windows version, build, CPU, RAM and GPU.
2. Open **Help → About LabVIEW**; note exact version/patch and 32/64-bit.
3. Verify myRIO Toolkit **2019** and matching Real-Time components; NI's myRIO toolkit requires 32-bit LabVIEW.
4. Open **Tools → Options → VI Server** and check VI Scripting functions/properties/methods availability.
5. Confirm you can create/edit a new VI locally without missing licenses.
6. Inspect existing Studica project **copy** for missing dependencies.
7. Inspect myRIO status in NI MAX; do not update firmware or flash FPGA automatically.
8. Install Git, Python and Ollama when PC capacity is known.

## M0 laboratory experiment

Write BuilderProbe.vi **inside LabVIEW 2019** using available VI Scripting nodes:

- create blank VI;
- add DBL controls A and B;
- add DBL indicator Sum;
- create native Add block-diagram primitive;
- resolve terminals and create three correct wires;
- save and close references;
- reopen output and inspect Run arrow;
- verify 2 + 3 = 5 and -1 + 0 = -1.

Document actual scripting class names and property availability. **Do not** invent LabVIEW VI binary files in Python.

## References

- [NI Enabling VI Scripting](https://www.ni.com/docs/en-US/bundle/labview/page/enabling-vi-scripting.html)
- [NI Wiring Objects Using VI Scripting](https://www.ni.com/docs/en-US/bundle/labview/page/tutorial-wiring-objects-using-vi-scripting.html)
- [NI LabVIEW myRIO 2019 compatibility](https://www.ni.com/pdf/manuals/375387f.html)

**Exit gate:** A screenshot plus the native generated VI opened and run on the exact intended LabVIEW 2019 installation.

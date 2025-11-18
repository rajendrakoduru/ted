from fpdf import FPDF
import os

# Create output directory if it doesn't exist
os.makedirs("sample_data", exist_ok=True)

# Create a new PDF document
pdf = FPDF()
pdf.add_page()
pdf.set_font("Arial", size=12)

# Add some content
pdf.cell(200, 10, txt="Test Document", ln=True, align='C')
pdf.ln(10)
pdf.multi_cell(0, 10, txt="This is a test PDF document created for testing the extraction workflow. It contains some sample text that can be used to verify the text extraction functionality.")
pdf.ln(10)
pdf.cell(0, 10, txt="Page 1 of 1", ln=True, align='C')

# Save the PDF
output_path = os.path.join("sample_data", "test.pdf")
pdf.output(output_path)
print(f"Created test PDF at: {os.path.abspath(output_path)}")

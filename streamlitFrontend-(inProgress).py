
import streamlit as st
from PIL import Image
from ocr_module import extract_text_from_image
from llm_module import extract_query_from_text
from database_module import query_medicine_info

st.set_page_config(page_title="Prescription Scanner", layout="wide")

st.title("🧾 Handwritten Prescription Scanner")

uploaded_file = st.file_uploader("Upload a prescription image", type=["png", "jpg", "jpeg"])

if uploaded_file:
    st.image(uploaded_file, caption="Uploaded Prescription", use_column_width=True)

    # # OCR                                                         this is code i was using before
    # with st.spinner("🔍 Extracting text with OCR..."):
    #     image = Image.open(uploaded_file)
    #     extracted_text = extract_text_from_image(image)
    # st.text_area("📄 Extracted Text", extracted_text, height=150)

    # LLM processing time
    with st.spinner("🤖 Understanding prescription..."):
        query = extract_query_from_text(extracted_text)
    st.success(f"🧠 LLM Query: {query}")

    # database
    with st.spinner("🔎 Looking up medicine info..."):
        results = query_medicine_info(query)

    if results:
        for med in results:
            st.subheader(med['name'])
            st.write(f"**Manufacturer:** {med['manufacturer_name']}")
            st.write(f"**Price:** ₹{med['price']}")
            st.write(f"**Side Effects:** {med['side_effects']}")
            st.write(f"**Drug Interactions:** {med['drug_interactions']}")
            st.write(f"**Description:** {med['medicine_desc']}")
            st.markdown("---")
    else:
        st.warning("No matching medicine found in the database.")
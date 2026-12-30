## there are comments throughout the code explaining each part of the pipeline. this isn't integrated with frontend
# so testing files are hardcoded and it only outputs to terminal for now. I didn't include env files in github due to 
# its sensitivity but those are required on the developers end to run the program.

import os
import json
import dropbox
import base64
from PIL import Image
from io import BytesIO
from dotenv import load_dotenv
import openai
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
from rapidfuzz import process
import pandas as pd

print("current working directory:", os.getcwd())
print("files in directory:", os.listdir())

# env stuff
load_dotenv()
DROPBOX_TOKEN = os.getenv("API_DROPBOX")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# google sheets
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)
sheet = client.open("dataStorage").sheet1
medicine_db_sheet = client.open("1mgDB").sheet1

# dropbox+openai LLM
dbx = dropbox.Dropbox(DROPBOX_TOKEN)
openai.api_key = OPENAI_API_KEY
folder_path = "/originalPrescriptions"

def image_to_base64(image: Image.Image, max_size=720) -> str:
    image.thumbnail((max_size, max_size))
    buffered = BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")

#1mg db
def load_medicine_database():
    records = medicine_db_sheet.get_all_records()
    print("database accessed: {} records loaded.".format(len(records)))
    return pd.DataFrame(records)
#fuzzy matching
def fuzzy_find_medicine_info(medicine_name, df):
    match, score, idx = process.extractOne(medicine_name, df['name'])
    if score > 80:
        print(f"matched '{medicine_name}' with '{match}' (score: {score})")
        record = df.iloc[idx]
        return {
            "matched_name": record.get("name", ""),
            "salt_composition": record.get("salt_composition", ""),
            "medicine_desc": record.get("medicine_desc", ""),
            "side_effects": record.get("side_effects", ""),
        }
    else:
        print(f"No suitable match found for '{medicine_name}' (score: {score})")
        return {"matched_name": "Not Found"}
#right now i have one file that I hardcode to test on, later it will be a variable based on the specific user file, can be multiple using a list
try:
    specific_file = "50.jpg"  # CURRENT TESTING FILE ////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////
    the_file = [specific_file]
except Exception as e:
    print(f"Error listing folder: {e}")
    the_file = []

medicine_df = load_medicine_database()

for idx, file_name in enumerate(the_file):
    print(f"\nProcessing: {file_name}")

    # list to collect medicine descriptions for this file
    medicine_descriptions = []

    try:
        _, response = dbx.files_download(f"{folder_path}/{file_name}")
        image = Image.open(BytesIO(response.content)).convert("RGB")
        base64_image = image_to_base64(image)
        # asking LLM to act as an OCR and extract all data
        completion = openai.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are a medical assistant that reads handwritten prescriptions and outputs data in JSON."},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Extract this information and return JSON: patient name (if present), medicine name(s), dosage, frequency, manufacturer (if visible), and typical side effects."},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64_image}"}},
                    ],
                },
            ],
            max_tokens=800,
        )
        # data in JSON
        result_json = completion.choices[0].message.content.strip()

        if result_json.startswith("```json"):
            result_json = result_json.lstrip("```json").rstrip("```").strip()
        elif result_json.startswith("```"):
            result_json = result_json.lstrip("```").rstrip("```").strip()

        print("\n*****CLEANED JSON *****\n")
        print(result_json)

        try:
            data = json.loads(result_json)
        except json.JSONDecodeError as json_err:
            print(f"JSON decoding error: {json_err}")
            continue

        file_link = f"https://www.dropbox.com/home{folder_path}/{file_name}?preview={file_name}"

        patient_name = data.get("patient_name") or data.get("patient name", "")
        meds = data.get("medications") or data.get("medicines") or []
        side_effects = data.get("side_effects") or data.get("typical side effects") or ""
# finding matches in database
        for med in meds:
            name = med.get("name") or med.get("medicine_name", "")
            dosage = med.get("dosage", "")
            frequency = med.get("frequency", "")
            manufacturer = med.get("manufacturer", "")

            info = fuzzy_find_medicine_info(name, medicine_df)

            # if found then get descriptions
            desc = info.get("medicine_desc", "")
            if desc and desc != "Not Found":
                medicine_descriptions.append(f"{info.get('matched_name', name)}: {desc}")

            usage_id = f"ID-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

            sheet.append_row([
                usage_id,
                file_link,
                patient_name,
                info.get("matched_name", name),
                dosage,
                frequency,
                side_effects or info.get("side_effects", ""),
                info.get("medicine_desc", ""),
                info.get("salt_composition", ""),
                info.get("drug_interactions", "")
            ])

        # print descriptions
        if medicine_descriptions:
            print("\n *****Medicine Descriptions*****")
            for md in medicine_descriptions:
                print(f"- {md}")

    except Exception as e:
        print(f"Error processing {file_name}: {e}")

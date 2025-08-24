import streamlit as st
import pandas as pd
import datetime
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import streamlit_authenticator as stauth
import firebase_admin
from firebase_admin import credentials
from pymongo import MongoClient
import plotly.express as px


# --- Firebase Setup ---
import firebase_admin
from firebase_admin import credentials

# Firebase if not already done
if not firebase_admin._apps:
    cred = credentials.Certificate("firebase_config.json")
    firebase_admin.initialize_app(cred)


# --- Authentication Setup ---
credentials_dict = {
    "usernames": {
        "user1": {
            "name": "Princy",
            "password": "$2b$12$EW2Jd37zhEO0SciFwl5r2.lRbTJLrTL0G4uI0Ulapsx1/xgH7tZre",
            "email": "princy@example.com"
        },
        "user2": {
            "name": "Demo",
            "password": "$2b$12$aZ1zlCONvrkXXT/yOBWN0usJnKMMYiSDryasJ5h/q2",
            "email": "demo@example.com"
        }
    }
}

authenticator = stauth.Authenticate(
    credentials_dict,
    cookie_name="healthcare_auth",   # cookie name
    key="abcdef",            # signature key
    cookie_expiry_days=1
)

# --- Login UI ---
authenticator.login()

if "authentication_status" in st.session_state:
    if st.session_state["authentication_status"]:
        authenticator.logout("🔒 Logout", "sidebar")
        name=st.session_state["name"]
        username = st.session_state["username"]
        user_email = credentials_dict["usernames"][username]["email"]
        
        st.sidebar.success(f"Welcome, {name} 👋")
    

        # --- MongoDB Setup ---
        mongo_uri = "mongodb+srv://princy242:princyt1234@cluster0.u6huh08.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"
        client = MongoClient(mongo_uri)
        db = client["healthcare_db"]
        collection = db["user_history"]

        # --- Load Dataset ---
        df = pd.read_csv("dataset.csv")
        symptom_list = [
            "itching", "skin_rash", "nodal_skin_eruptions", "continuous_sneezing", "shivering",
            "chills", "joint_pain", "stomach_pain", "acidity", "ulcers_on_tongue",
            "muscle_wasting", "vomiting", "burning_micturition", "spotting_urination",
            "fatigue", "weight_gain", "anxiety", "cold_hands_and_feets", "mood_swings",
            "weight_loss", "restlessness", "lethargy", "patches_in_throat", "irregular_sugar_level",
            "cough", "high_fever", "sunken_eyes", "breathlessness", "sweating"
        ]


        df['all_symptoms'] = df[df.columns[1:]].apply(lambda x: ' '.join(x.dropna().astype(str)), axis=1)
        df['all_symptoms'] = df['all_symptoms'].str.lower().str.replace('_', ' ').str.strip()

        # --- TF-IDF Setup ---
        vectorizer = TfidfVectorizer()
        tfidf_matrix = vectorizer.fit_transform(df['all_symptoms'])

        # --- Recommendation Logic ---
        def recommend_diseases(user_symptoms, top_n=5):
            user_input = ' '.join(user_symptoms).lower().replace('_', ' ')
            user_vector = vectorizer.transform([user_input])
            similarity = cosine_similarity(user_vector, tfidf_matrix)
            df['similarity'] = similarity[0]
            top_recommendations = df.sort_values(by='similarity', ascending=False)
            top_unique = top_recommendations.drop_duplicates(subset='Disease').head(top_n)
            return top_unique[['Disease', 'all_symptoms', 'similarity']]

                # --- Tabs UI ---
        tab1, tab2, tab3 = st.tabs(["🩺 Disease Recommender", "📜 My History", "🛠 Admin Panel"])

        with tab1:
            st.title("🩺 Symptom-Based Disease Recommender")

            # Dropdown input instead of text
            selected_symptoms = st.multiselect(
                "Select symptoms from the list below:",
                options=symptom_list
            )

            if st.button("🔍 Recommend"):
                if selected_symptoms:
                    symptoms = selected_symptoms
                    results = recommend_diseases(symptoms)

                    st.subheader("📋 Top Disease Recommendations:")
                    st.dataframe(results)

                    # Save to MongoDB
                    data_to_store = {
                        "email": user_email,
                        "input_symptoms": symptoms,
                        "recommendations": results['Disease'].tolist(),
                        "timestamp": datetime.datetime.now()
                    }
                    collection.insert_one(data_to_store)
                    st.success("✅ Your response has been saved.")
                else:
                    st.warning("⚠️ Please select at least one symptom.")

        with tab2:
            st.subheader("📜 Your Previous Searches")
            user_records = list(collection.find({"email": user_email}).sort("timestamp", -1))

            if user_records:
                # -----------------------------
                # 🧠 Personalized Summary Section
                # -----------------------------
                st.markdown("### 🧠 Summary Insights:")

                total_searches = len(user_records)
                all_symptoms = []
                all_recommendations = []

                for record in user_records:
                    all_symptoms.extend(record.get("input_symptoms", []))
                    all_recommendations.extend(record.get("recommendations", []))

                # Create frequency count
                symptom_freq = pd.Series(all_symptoms).value_counts().head(5)
                recommendation_freq = pd.Series(all_recommendations).value_counts().head(5)

                # Show summary
                st.markdown(f"- **Total Searches:** {total_searches}")
                st.markdown("- **Top Symptoms You've Entered:**")
                st.write(symptom_freq)

                st.markdown("- **Top Diseases You've Been Recommended:**")
                st.write(recommendation_freq)

                # Optional tip
                top_symptom = symptom_freq.index[0] if not symptom_freq.empty else None
                if top_symptom:
                    st.info(f"💡 Tip: You often mention **{top_symptom}**. Stay hydrated, avoid stress, and consult a dermatologist if needed!")

                st.markdown("---")

                # -----------------------------
                # 📜 Detailed Search History
                # -----------------------------
                for record in user_records:
                    st.markdown(f"**🗓️ {record['timestamp'].strftime('%Y-%m-%d %H:%M:%S')}**")
                    st.markdown(f"- **Symptoms:** `{', '.join(record['input_symptoms'])}`")
                    st.markdown(f"- **Recommendations:** {', '.join(record['recommendations'])}")
                    st.markdown("---")

            else:
                st.info("No history found yet. Submit a recommendation to get started.")
        with tab3:
            if username == "user1":  
                st.subheader("🛠 Admin Panel: All User Activity")

                # Fetch all records from MongoDB
                all_records = list(collection.find().sort("timestamp", -1))

                if all_records:
                    # Convert to DataFrame
                    admin_df = pd.DataFrame(all_records)
                    admin_df['timestamp'] = pd.to_datetime(admin_df['timestamp'])

                    # Clean up _id field
                    if '_id' in admin_df.columns:
                        admin_df.drop(columns=['_id'], inplace=True)

                    # Show table
                    st.dataframe(admin_df)

                    # Download button
                    csv = admin_df.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="⬇️ Download All User Data as CSV",
                        data=csv,
                        file_name='all_user_history.csv',
                        mime='text/csv'
                    )
                    st.markdown("### 📊 Visual Insights")
                    all_symptoms = []
                    all_recommendations = []
                    for record in all_records:
                        all_symptoms.extend(record.get("input_symptoms", []))
                        all_recommendations.extend(record.get("recommendations", []))

                    if all_symptoms:
                        symptom_df = pd.DataFrame(all_symptoms, columns=["Symptom"])
                        symptom_count = symptom_df["Symptom"].value_counts().reset_index()
                        symptom_count.columns = ["Symptom", "Count"]
                        fig_symptoms = px.bar(symptom_count, x="Symptom", y="Count", title="Top 5 Most Entered Symptoms", color="Symptom")
                        st.plotly_chart(fig_symptoms)

                    if all_recommendations:
                        disease_df = pd.DataFrame(all_recommendations, columns=["Disease"])
                        disease_count = disease_df["Disease"].value_counts().reset_index()
                        disease_count.columns = ["Disease", "Count"]
                        fig_disease = px.pie(disease_count.head(5), names="Disease", values="Count", title="Top 5 Recommended Diseases")
                        st.plotly_chart(fig_disease)
                else:
                    st.info("No user records found in the database.")
            else:
                st.warning("⚠️ You do not have access to this section.")

    elif st.session_state["authentication_status"] is False:
        st.error("❌ Invalid username or password")
    elif st.session_state["authentication_status"] is None:
        st.warning("🔐 Please enter your username and password")
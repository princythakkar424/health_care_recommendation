import streamlit_authenticator as stauth

# Step 1: List your plain text passwords
passwords = ['1234', 'demo']

# Step 2: Generate hashed passwords
hashed_passwords = stauth.Hasher(passwords).generate()

# Step 3: Print them
print("Hashed passwords:")
for p in hashed_passwords:
    print(p)

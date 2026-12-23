import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(
    os.environ["SUPABASE_URL"],
    os.environ["SUPABASE_KEY"]
)

email = input("Enter your email: ").strip()

supabase.auth.sign_in_with_otp({
    "email": email,
    "options": {
        "should_create_user": True
    }
})

print("OTP sent successfully!")

otp = input("Enter received OTP: ").strip()

response = supabase.auth.verify_otp({
    "email": email,
    "token": otp,
    "type": "email"
})

if response.session:
    print("Authentication successful!")
    print("User ID:", response.user.id)
    print("Email:", response.user.email)
else:
    print("Authentication failed!")
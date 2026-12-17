import os
from dotenv import load_dotenv
import glob

# Import namespaces
from openai import OpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider



def main(): 
    # Clear the console
    os.system('cls' if os.name == 'nt' else 'clear')

    client = None
    vector_store = None
    try:
        # Get configuration settings 
        load_dotenv()
        azure_openai_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
        model_deployment = os.getenv("MODEL_DEPLOYMENT")

        # Initialize the OpenAI client
        token_provider = get_bearer_token_provider(
            DefaultAzureCredential(), "https://ai.azure.com/.default"
        )

        client = OpenAI(
            base_url = azure_openai_endpoint,
            api_key = token_provider
        )



        # Create vector store and upload files
        print("Creating vector store and uploading files...")
        pdfs = glob.glob("brochures/*.pdf")
        if not pdfs:
            raise RuntimeError("No PDFs found in brochures folder")

        vector_store = client.vector_stores.create(name="Margie's Travel")
        print(f"Created vector store: {vector_store.id}")

        for path in pdfs:
            name = os.path.basename(path)
            with open(path, "rb") as file:
                result = client.vector_stores.files.upload_and_poll(
                    vector_store_id=vector_store.id, file=file
                )
            print(name, result.status, result.last_error)
            if result.status != "completed":
                raise RuntimeError(f"Upload failed: {name}: {result.last_error}")
        # Track conversation state
        last_response_id = None

        # Loop until the user wants to quit
        while True:
            input_text = input('\nEnter a question (or type "quit" to exit): ')
            if input_text.lower() == "quit":
                break
            if len(input_text) == 0:
                print("Please enter a question.")
                continue

            # Get a response using tools
            response = client.responses.create(
                model=model_deployment,
                input=input_text,
                instructions="""
                You are a travel assistant that provides information on travel services available from Margie's Travel.
                Answer questions about services offered by Margie's Travel using the provided travel brochures.
                Search the web for general information about destinations or current travel advice.
                """,
                **({"previous_response_id": last_response_id} if last_response_id is not None else {}),
                tools=[
                    {
                        "type":"file_search",
                        "vector_store_ids": [vector_store.id]
                    },
                    {
                        "type":"web_search"
                    }
                ]
            )

            print(response.output_text)
            last_response_id=response.id
            



    except Exception as ex:
        print(ex)
    finally:
        if client is not None and vector_store is not None:
            try:
                client.vector_stores.delete(vector_store.id)
            except Exception as ex:
                print(f"Failed to delete temporary vector store {vector_store.id}: {ex}")

if __name__ == '__main__': 
    main()
